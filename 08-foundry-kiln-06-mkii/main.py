from pathlib import Path
P=Path(__file__).parent
for src in ['core','body','limbs','details','finish','yard']:
    f=P/(src+'.py')
    exec(compile(f.read_text(),str(f),'exec'))
