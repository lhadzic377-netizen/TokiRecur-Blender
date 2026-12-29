import bpy


def use_gpu():
    """Selects the HIP GPU when the ROCm runtime is visible, otherwise the CPU."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "HIP"
        prefs.refresh_devices()
        gpus = [d for d in prefs.get_devices_for_type("HIP") if d.type == "HIP"]
    except Exception as exc:
        print("DEVICE HIP unavailable:", exc)
        gpus = []
    if not gpus:
        bpy.context.scene.cycles.device = "CPU"
        print("DEVICE CPU", flush=True)
        return "CPU"
    for d in prefs.devices:
        d.use = d.type == "HIP"
    bpy.context.scene.cycles.device = "GPU"
    bpy.context.scene.cycles.denoising_use_gpu = True
    print("DEVICE GPU", [d.name for d in gpus], flush=True)
    return "GPU"
