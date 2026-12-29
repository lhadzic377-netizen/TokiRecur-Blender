from pathlib import Path
import openvdb as vdb,numpy as np
P=Path(__file__).parent
for name in ['GroundCloud','Venting']:
    data=np.load(P/(name+'.npz'))
    tr=vdb.createLinearTransform(voxelSize=float(data['step']))
    tr.postTranslate(tuple(data['origin']))
    assert np.allclose(tr.indexToWorld((0,0,0)),data['origin'])
    grids=[]
    for key in ['density','ember']:
        a=vdb.FloatGrid()
        a.copyFromArray(data[key])
        a.gridClass=vdb.GridClass.FOG_VOLUME
        a.name=key;a.transform=tr
        grids.append(a)
    vdb.write(str(P/(name+'.vdb')),grids=grids)
    print(name,[g.activeVoxelCount() for g in grids])
