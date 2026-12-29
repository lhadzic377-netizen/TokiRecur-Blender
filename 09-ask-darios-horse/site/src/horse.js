import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const calm = matchMedia('(prefers-reduced-motion: reduce)');
const phone = matchMedia('(pointer: coarse)').matches && Math.min(screen.width, screen.height) < 820;

/** Sky, hills, dry grass and a warm sun, so reflections match the photo behind him. */
function paddockLight(renderer) {
  const world = new THREE.Scene();
  const dome = new THREE.Mesh(
    new THREE.SphereGeometry(20, 48, 32),
    new THREE.ShaderMaterial({
      side: THREE.BackSide,
      vertexShader: 'varying vec3 d; void main(){ d = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: `varying vec3 d;
        void main(){
          float h = normalize(d).y;
          vec3 sky = mix(vec3(.82,.88,.94), vec3(.30,.48,.78), smoothstep(.02,.75,h));
          vec3 hills = vec3(.17,.21,.11);
          vec3 grass = mix(vec3(.46,.36,.17), vec3(.30,.23,.11), smoothstep(-.1,-.8,h));
          vec3 c = mix(hills, sky, smoothstep(.02,.10,h));
          c = mix(grass, c, smoothstep(-.12,-.04,h));
          gl_FragColor = vec4(c, 1.);
        }`,
    }),
  );
  world.add(dome);
  const glow = (color, power, x, y, z, w, h) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
    m.position.set(x, y, z);
    m.lookAt(0, 0, 0);
    world.add(m);
  };
  glow('#ffe2b4', 14, 9, 10, 8, 4, 4);
  glow('#dfeaff', 2.2, -11, 5, 6, 5, 7);
  const pmrem = new THREE.PMREMGenerator(renderer);
  const map = pmrem.fromScene(world, 0.02).texture;
  pmrem.dispose();
  return map;
}

export async function createHorse(canvas, onProgress) {
  const renderer = new THREE.WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: 'high-performance' });
  renderer.toneMapping = THREE.NeutralToneMapping;
  renderer.toneMappingExposure = 1.02;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;

  const scene = new THREE.Scene();
  scene.environment = paddockLight(renderer);
  scene.environmentIntensity = 1.05;
  const camera = new THREE.PerspectiveCamera(24, 1, 0.5, 20);

  const sun = new THREE.DirectionalLight('#ffe9cd', 4.6);
  sun.position.set(3.4, 4.3, 2.9);
  sun.target.position.set(0, 1.5, 0.5);
  sun.castShadow = true;
  sun.shadow.mapSize.setScalar(phone ? 1024 : 2048);
  Object.assign(sun.shadow.camera, { left: -1.5, right: 1.5, top: 1.3, bottom: -1.7, near: 1, far: 9 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.012;
  sun.shadow.radius = 5;
  scene.add(sun, sun.target);

  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  const url = `${import.meta.env.BASE_URL}model/${phone ? 'horse-phone' : 'horse'}.glb`;
  const size = phone ? 7.3e6 : 10.7e6;
  const gltf = await loader.loadAsync(url, (e) => onProgress(Math.min(1, e.loaded / (e.total || size))));
  const root = gltf.scene;
  const bones = {}, lids = [];
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (o.isBone) {
      bones[o.name] = { bone: o, rest: o.getWorldQuaternion(new THREE.Quaternion()), clean: o.quaternion.clone() };
    }
    if (!o.isMesh) return;
    o.frustumCulled = false;
    const m = o.material;
    const skin = m.name.includes('Web'), hair = m.name.includes('Hair');
    o.castShadow = skin || (hair && !phone && !m.name.includes('Fine'));
    o.receiveShadow = !m.name.includes('Eye');
    if (skin) {
      m.side = THREE.FrontSide;
      m.color.set('#eef4ff');
      m.aoMap = m.roughnessMap;
      m.metalness = 0;
      m.metalnessMap = null;
      for (const t of [m.map, m.normalMap, m.roughnessMap]) t.anisotropy = renderer.capabilities.getMaxAnisotropy();
    }
    if (hair) m.color.set(m.name.includes('Fine') ? '#ffffff' : '#b4bfce');
    if (m.name.includes('Eye')) {
      m.envMapIntensity = 0.42;
      m.roughness = 0.16;
    }
    const i = o.morphTargetDictionary?.blink;
    if (i !== undefined) lids.push((v) => { o.morphTargetInfluences[i] = v; });
  });
  scene.add(root);

  /* ---------------------------------------------------------------- framing */
  const TARGET = new THREE.Vector3(0.03, 1.66, 0.86);
  const DIR = new THREE.Vector3(0.60, 0.035, 1).normalize();
  function frame() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    renderer.setSize(w, h, false);
    const tall = w < 761 || w <= h;
    // metres that must stay in view across and down
    const down = tall ? Math.max(1.12 / (w / h), 1.9) : Math.max(1.30, 2.05 / (w / h));
    camera.aspect = w / h;
    camera.position.copy(TARGET).addScaledVector(DIR, down / 2 / Math.tan(THREE.MathUtils.degToRad(12)));
    camera.lookAt(TARGET);
    camera.setViewOffset(w, h, tall ? -0.02 * w : -0.215 * w, tall ? 0.04 * h : 0, w, h);
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(frame).observe(canvas);
  frame();

  /* -------------------------------------------------------------- animation */
  const mixer = new THREE.AnimationMixer(root);
  const clip = (n) => mixer.clipAction(THREE.AnimationClip.findByName(gltf.animations, n));
  const idle = clip('Idle');
  if (!calm.matches) idle.play();
  const gestures = { yes: clip('Yes'), no: clip('No') };
  for (const g of Object.values(gestures)) {
    g.setLoop(THREE.LoopOnce, 1);
    g.clampWhenFinished = true;
  }

  const gaze = { x: 0, y: 0, tx: 0, ty: 0, weight: 1 };
  const mood = { ears: 0, earsTo: 0, turn: 0, turnTo: 0, tilt: 0, tiltTo: 0 };
  let listening = false, answering = false;
  addEventListener('pointermove', (e) => {
    if (e.pointerType !== 'mouse' || calm.matches) return;
    gaze.tx = (e.clientX / innerWidth) * 2 - 1;
    gaze.ty = (e.clientY / innerHeight) * 2 - 1;
  }, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { gaze.tx = gaze.ty = 0; });

  let nextBlink = 2.2, blinkAt = -1;
  const e = new THREE.Euler(0, 0, 0, 'YXZ'), q = new THREE.Quaternion(), inv = new THREE.Quaternion();
  /** Adds a turn, given in the horse's own axes, on top of whatever clip is playing. */
  function nudge(name, pitch, yaw, roll = 0) {
    const b = bones[name];
    q.setFromEuler(e.set(pitch, yaw, roll));
    inv.copy(b.rest).invert();
    b.bone.quaternion.multiply(inv.multiply(q).multiply(b.rest));
  }

  const ease = (from, to, rate, dt) => from + (to - from) * (1 - Math.exp(-rate * dt));
  const timer = new THREE.Timer();
  timer.connect(document);
  let time = 0;

  function tick(stamp) {
    timer.update(stamp);
    const dt = Math.min(timer.getDelta(), 0.05);
    time += dt;
    // The mixer skips writing values that have not changed, so take last frame's nudges off first.
    for (const n in bones) bones[n].bone.quaternion.copy(bones[n].clean);
    mixer.update(dt);
    for (const n in bones) bones[n].clean.copy(bones[n].bone.quaternion);

    gaze.weight = ease(gaze.weight, answering ? 0 : 1, 5, dt);
    gaze.x = ease(gaze.x, gaze.tx, 2.6, dt);
    gaze.y = ease(gaze.y, gaze.ty, 2.6, dt);
    mood.ears = ease(mood.ears, mood.earsTo, 9, dt);
    mood.turn = ease(mood.turn, mood.turnTo, 3.5, dt);
    mood.tilt = ease(mood.tilt, mood.tiltTo, 4, dt);
    const yaw = (gaze.x * 0.13 + 0.03) * gaze.weight + mood.turn;
    const pitch = gaze.y * 0.075 * gaze.weight;
    nudge('neck2', pitch * 0.3, yaw * 0.3);
    nudge('neck3', pitch * 0.3, yaw * 0.3);
    nudge('head', pitch * 0.6, yaw * 0.6, mood.tilt);
    nudge('ear_L', mood.ears * 0.16, -mood.ears * 0.22);
    nudge('ear_R', mood.ears * 0.16, mood.ears * 0.22);

    if (blinkAt < 0 && time > nextBlink) blinkAt = time;
    if (blinkAt >= 0) {
      const t = time - blinkAt;
      const v = t < 0.09 ? t / 0.09 : t < 0.13 ? 1 : Math.max(0, 1 - (t - 0.13) / 0.17);
      const s = v * v * (3 - 2 * v);
      for (const set of lids) set(s);
      if (t > 0.3) {
        blinkAt = -1;
        nextBlink = time + 1.8 + Math.random() * 4.5;
      }
    }
    renderer.render(scene, camera);
  }

  await renderer.compileAsync(scene, camera);
  renderer.setAnimationLoop(tick);

  const settle = () => {
    mood.earsTo = listening ? 1 : 0;
    mood.turnTo = listening ? 0.10 : 0;
    mood.tiltTo = 0;
  };

  return {
    listen(on) {
      listening = on;
      if (!answering) settle();
    },
    /** A short beat before the answer: ears up, a blink, head cocked. */
    consider() {
      answering = true;
      mood.earsTo = 1;
      mood.turnTo = 0.10;
      mood.tiltTo = calm.matches ? 0 : 0.10;
      if (blinkAt < 0) nextBlink = time + 0.25;
    },
    answer(verdict) {
      const g = gestures[verdict];
      mood.earsTo = 0;
      mood.tiltTo = 0;
      mood.turnTo = 0.05;
      g.reset().setEffectiveWeight(1).fadeIn(0.12).play();
      idle.fadeOut(0.12);
      return new Promise((resolve) => {
        const end = (ev) => {
          if (ev.action !== g) return;
          mixer.removeEventListener('finished', end);
          g.fadeOut(0.5);
          if (!calm.matches) idle.reset().setEffectiveWeight(1).fadeIn(0.5).play();
          answering = false;
          settle();
          resolve();
        };
        mixer.addEventListener('finished', end);
      });
    },
  };
}
