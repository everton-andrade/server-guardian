import gzip
import hashlib
import json
import math
import struct
import wave

import pytest

from lab.audio_acceptance import analyze
from lab.verify_parity import verify_audio_capture


def tone(path, frequency):
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((1, 2, 48000, 0, 'NONE', 'not compressed'))
        stream.writeframes(b''.join(struct.pack('<h', round(4000 * math.sin(2 * math.pi * frequency * i / 48000))) for i in range(12000)))


@pytest.mark.parametrize('frequency, expected', [(1000, 'passed'), (400, 'failed'), (0, 'failed')])
def test_acceptance_requires_the_known_tone_not_just_audio_bytes(tmp_path, frequency, expected):
    path=tmp_path/'capture.wav';tone(path,frequency)
    assert analyze(path,{'phase':[0,path.stat().st_size]})['status']==expected


def test_audio_verifier_rejects_a_forged_success_even_when_all_hashes_match(tmp_path):
    label='parity_initial';path=tmp_path/'capture.wav';tone(path,0)
    raw=path.read_bytes();audio=tmp_path/'audio';audio.mkdir();capture=audio/(label+'.wav.gz');capture.write_bytes(gzip.compress(raw,mtime=0))
    session=dict(qemu_pid=123,process_start_ticks='456');boot='a3d57b0e-8a82-4918-a8db-60513b0945cb';ranges=[0,len(raw)]
    (tmp_path/(label+'-desktop.json')).write_text(json.dumps(dict(boot_id=boot,audio_capture_session=session,audio_capture_bytes=ranges)))
    record=dict(status='passed',file=capture.name,sha256=hashlib.sha256(capture.read_bytes()).hexdigest(),raw_sha256=hashlib.sha256(raw).hexdigest(),boot_id=boot,capture_session=session,ranges={label:ranges},analysis=dict(status='passed'))
    with pytest.raises(AssertionError,match='1000 Hz'):verify_audio_capture(tmp_path,label,record)
