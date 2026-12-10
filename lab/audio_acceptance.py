"""Confirm the known test tone in each native Desktop checkpoint capture."""
from array import array
import argparse,json,math,struct,sys,wave
from pathlib import Path

def data_offset(path):
    with path.open('rb') as f:
        if f.read(4)!=b'RIFF':raise ValueError('Not a finalized RIFF capture')
        f.read(4)
        if f.read(4)!=b'WAVE':raise ValueError('Not a finalized WAVE capture')
        while True:
            head=f.read(8)
            if len(head)!=8:raise ValueError('No WAV data chunk')
            kind,size=struct.unpack('<4sI',head)
            if kind==b'data':return f.tell()
            f.seek(size+(size%2),1)

def analyze(path,ranges):
    offset=data_offset(path);results=[]
    with wave.open(str(path),'rb') as stream:
        if stream.getsampwidth()!=2:raise ValueError('Expected signed 16-bit PCM')
        rate,channels=stream.getframerate(),stream.getnchannels();width=2*channels
        for phase in ranges:
            start,end=ranges[phase];first=max(0,(start-offset+width-1)//width);last=min(stream.getnframes(),(end-offset)//width)
            if last<=first:raise ValueError('No captured samples for '+phase)
            stream.setpos(first);remaining=last-first;peak=0.;strength=0.
            while remaining:
                count=min(remaining,rate//10);raw=stream.readframes(count);remaining-=count
                data=array('h',raw)[::channels]
                if sys.byteorder!='little':data.byteswap()
                if not data:break
                rms=math.sqrt(sum(x*x for x in data)/len(data))
                real=sum(x*math.cos(2*math.pi*1000*n/rate) for n,x in enumerate(data));imag=sum(x*math.sin(2*math.pi*1000*n/rate) for n,x in enumerate(data))
                tone=math.sqrt(2*(real*real+imag*imag))/len(data)
                if rms>500:strength=max(strength,tone/rms)
                peak=max(peak,rms)
            results.append(dict(phase=phase,status='passed' if peak>500 and strength>.75 else 'failed',peak_rms=round(peak,2),tone_1000hz_ratio=round(strength,4),first_frame=first,last_frame=last))
    return dict(status='passed' if all(r['status']=='passed' for r in results) else 'failed',sample_rate=rate,channels=channels,peak_rms=max(r['peak_rms'] for r in results),tone_1000hz_ratio=min(r['tone_1000hz_ratio'] for r in results),phases=results,scope='Synthetic playback through emulated output, separately checked before/after apply/reboots/recovery; not physical speaker or microphone certification')

