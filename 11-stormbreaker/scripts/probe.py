import bpy


def describe(tree_type, node_type):
    tree = bpy.data.node_groups.new("probe", tree_type)
    node = tree.nodes.new(node_type)
    print(node_type)
    for s in node.inputs:
        print("   in", s.name, s.type, getattr(s, "default_value", None))
    print("   out", [s.name for s in node.outputs])


describe("CompositorNodeTree", "CompositorNodeGlare")
describe("CompositorNodeTree", "CompositorNodeLensdist")
describe("CompositorNodeTree", "CompositorNodeEllipseMask")
print([p for p in bpy.context.scene.bl_rna.properties.keys() if "compos" in p])

prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("HIP",):
    try:
        prefs.compute_device_type = kind
        prefs.refresh_devices()
        print(kind, [(d.name, d.type) for d in prefs.get_devices_for_type(kind)])
    except Exception as e:
        print(kind, "ERR", e)
