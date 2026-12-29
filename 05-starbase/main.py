from pathlib import Path
P=Path(__file__).parent
for name in ('stack','pad','effects'):
    path=P/(name+'.py')
    exec(compile(path.read_text(),str(path),'exec'))
