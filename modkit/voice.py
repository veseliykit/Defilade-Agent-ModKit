"""Manifest-driven PCM inspection, optional preparation and timed Vorbis banks."""
from array import array
from collections import defaultdict
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import wave
from .core import need, finite, read, inside, files, issue, result, tool, blocked, digest, save


def wavinfo(path):
    with wave.open(str(path), "rb") as f:
        rate, frames = f.getframerate(), f.getnframes()
        width, channels = f.getsampwidth(), f.getnchannels()
        need(rate and frames and f.getcomptype() == "NONE", "empty or compressed WAV")
        h = hashlib.sha256(str((rate, width, channels)).encode())
        left = frames * width * channels
        while left > 0:
            chunk = f.readframes(65536)
            need(chunk, "truncated PCM")
            left -= len(chunk)
            h.update(chunk)
    return dict(rate=rate, duration=frames/rate, channels=channels, width=width, pcm=h.hexdigest())


def invoke(args, data=None):
    proc = subprocess.run([tool("ffmpeg"), "-nostdin", "-v", "error", *args],
                          input=data, capture_output=True, timeout=180)
    if proc.returncode:
        raise RuntimeError("FFmpeg failed. Check codecs and audio input.")
    return proc.stdout


def render(path, cap, rate, speed, gain):
    effects = ["aresample=" + str(rate)]
    if speed > 1:
        effects.extend(["apad=pad_dur=0.15", "atempo=" + str(speed)])
    effects.append("volume=" + str(gain))
    data = invoke(["-i", str(path.resolve()), "-af", ",".join(effects), "-ac", "1",
                   "-ar", str(rate), "-f", "s16le", "-"])
    values = array("h", data)
    if sys.byteorder != "little":
        values.byteswap()
    end = round(cap * rate)
    if any(abs(x) > 450 for x in values[end:]):
        return None, "voice.tail"
    if not any(abs(x) > 100 for x in values[:end]):
        return None, "voice.silent"
    if any(abs(x) >= 32767 for x in values[:end]):
        return None, "voice.clipped"
    return data[:end*2], None


def voice(path, mode, out, dry=False):
    cfg = read(path)
    need(set(cfg) <= {"root","takes","rate","channels","inputs","gain","max_tempo","min_duration"},
         "unknown voice field")
    source = inside(path.parent, cfg["root"])
    rate, channels = cfg.get("rate", 48000), cfg.get("channels", 1)
    rates = cfg.get("inputs", [44100,48000])
    gain, limit = cfg.get("gain", 1), cfg.get("max_tempo", 1.25)
    minimum = cfg.get("min_duration", .03)
    need(type(rate) is int and 8000 <= rate <= 96000 and channels == 1
         and isinstance(rates, list) and rates and all(type(r) is int and r > 0 for r in rates)
         and finite(gain, .01) and gain <= 8 and finite(limit, 1) and limit <= 2
         and finite(minimum, .001), "invalid mono audio settings")
    takes = cfg["takes"]
    need(isinstance(takes, list) and takes, "at least one slot required")
    banks, caps, issues, recordings = defaultdict(list), {}, [], {}
    for row in takes:
        need(set(row) <= {"file","bank","start","duration","text","id"}, "unexpected take field")
        name, bank, start, duration = (row[k] for k in ("file","bank","start","duration"))
        inside(source, name)
        inside(out, "voice/banks/" + bank)
        need(re.fullmatch(r"[a-z0-9_/-]+\.ogg", bank) and finite(start) and finite(duration, minimum)
             and start + duration <= 3600, "invalid bank name or timing")
        if not re.fullmatch(r"[a-z0-9_/-]+\.wav", name):
            issues.append(issue("voice.name", name, expected="lowercase slug.wav"))
        banks[bank].append((start,name,duration))
        caps[name] = min(caps.get(name, duration), duration)
    for bank, slots in banks.items():
        slots.sort()
        end = 0
        for start, n, length in slots:
            if round(start*rate) < end:
                issues.append(issue("voice.overlap", bank, n, end, round(start*rate)))
            end = round(start*rate) + round(length*rate)
    pcm, ready = {}, set()
    actual = {f.relative_to(source).as_posix() for f in files(source)} if source.is_dir() else set()
    for name in sorted(actual - caps.keys()):
        issues.append(issue("voice.extra", name, expected="declared recording", status="warning"))
    for name, cap in caps.items():
        if name not in actual:
            issues.append(issue("voice.missing", name, expected="recording", observed="absent"))
            continue
        try:
            info = wavinfo(source/name)
        except (ValueError, wave.Error, EOFError, OSError):
            issues.append(issue("voice.invalid", name, expected="complete PCM WAV"))
            continue
        recordings[name] = info
        dur = info["duration"]
        if info["pcm"] in pcm:
            issues.append(issue("voice.duplicate", name, expected="unique PCM", observed=pcm[info["pcm"]]))
            continue
        pcm[info["pcm"]] = name
        if info["channels"] != channels or info["width"] not in (2,3) or info["rate"] not in rates:
            issues.append(issue("voice.format", name, expected=[channels,[16,24],rates],
                                observed=[info["channels"],info["width"]*8,info["rate"]]))
        elif dur > cap*limit or dur < minimum:
            issues.append(issue("voice.duration", name, expected=[minimum,cap*limit], observed=dur))
        else:
            if dur > cap or dur < .42 * cap:
                issues.append(issue("voice.tempo" if dur > cap else "voice.short", name,
                                    expected=cap, observed=dur, status="warning"))
            ready.add(name)
    summary = dict(recordings=len(caps), ready=len(ready), slots=len(takes), banks=len(banks),
                   ready_slots=sum(1 for r in takes if r["file"] in ready),
                   duration_s=round(sum(i["duration"] for i in recordings.values()),5),
                   rate=rate, dry_run=dry)
    details = dict(recordings=recordings, coverage={b:{"slots":len(s), "missing_or_invalid":sorted(
                   {n for _,n,_ in s if n not in ready})} for b,s in banks.items()})
    data = result(summary, issues, details)
    if mode == "check" or blocked(data):
        return data
    if not tool("ffmpeg"):
        issues.append(issue("tool.ffmpeg", path, status="inconclusive", expected="FFmpeg with libvorbis"))
        return data
    dest = inside(out, "voice")
    for item in (source.resolve(), path.resolve()):
        need(not dest.resolve().is_relative_to(item) and not item.is_relative_to(dest.resolve()),
             "voice outputs overlap inputs")
    if dry:
        summary["render"] = "skipped"
        return data
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        stage = Path(tmp)
        prepared = {}
        for name, cap in caps.items():
            raw, error = render(source/name, cap, rate, max(1,recordings[name]["duration"]/cap), gain)
            if error:
                issues.append(issue(error, name, expected="audible PCM within slot and headroom"))
                return data
            target = inside(stage, "prepared/" + name)
            prepared[name] = target
            target.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(target), "wb") as w:
                w.setparams((1,2,rate,0,"NONE",""))
                w.writeframes(raw)
        if mode == "build":
            for bank, slots in banks.items():
                target = inside(stage, "banks/" + bank)
                target.parent.mkdir(parents=True, exist_ok=True)
                scratch = stage/"mix.wav"
                with wave.open(str(scratch), "wb") as w:
                    w.setparams((1,2,rate,0,"NONE",""))
                    for start, name, length in slots:
                        gap = round(start*rate) - w.tell()
                        need(gap >= 0, "overlap after resampling")
                        while gap > 0:
                            w.writeframesraw(bytes(2*min(rate,gap)))
                            gap -= rate
                        with wave.open(str(prepared[name]),"rb") as clip:
                            w.writeframesraw(clip.readframes(clip.getnframes()))
                    total = round(start*rate) + round(length*rate)
                    w.writeframesraw(bytes((total-w.tell())*2))
                invoke(["-i",str(scratch),"-c:a","libvorbis","-q:a","5",str(target)])
                scratch.unlink()
                invoke(["-xerror","-i",str(target),"-f","null","-"])
                details["coverage"][bank]["samples"] = total
            summary["assembled"] = len(banks)
        mapping = {f.relative_to(stage).as_posix():digest(f) for f in files(stage)}
        save(stage/"outputs.json", mapping)
        pending = [(f,inside(dest,f.relative_to(stage).as_posix())) for f in files(stage)]
        for src, dst in pending:
            dst.parent.mkdir(parents=True, exist_ok=True)
            src.replace(dst)
        summary.update(prepared=len(prepared), output=str(dest))
    return data
