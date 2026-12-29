from pathlib import Path
P=Path(__file__).parent
for source in ['core','body','limbs','yard']:
    file=P/(source+'.py')
    exec(compile(file.read_text(),str(file),'exec'))
