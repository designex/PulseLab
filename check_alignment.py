from pathlib import Path
import sys,tempfile
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'Runtime/Editor/engine'))
from process import audio,ALIGN
from audio_cpp import Aligner
with tempfile.TemporaryDirectory(dir=root) as tmp:
    x=audio(sys.argv[1],16000,False)
    result=Aligner(root/'Models'/ALIGN,Path(tmp),False,print).align((x,16000),sys.argv[3],sys.argv[2])[0]
    assert result and all(0<=r.start_time<=r.end_time<=len(x)/16000 for r in result)
    for r in result:print(r.text,r.start_time,r.end_time)
