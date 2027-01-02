import { playCoin } from "./coin-sound";
import { goalMood, type Mood } from "./moods";
import {
  FALL,
  GESTURES,
  MOODS,
  REST,
  SPRINGS,
  type Channel,
  type FaceName,
  type Gesture,
  type Pose,
} from "./poses";

const IMAGES = import.meta.glob<string>("../assets/pigbot/*.png", {
  eager: true,
  query: "?url",
  import: "default",
});
const imageOf = (part: string) => IMAGES[`../assets/pigbot/${part}.png`]!;

// The drawing was made on a 3072 x 3072 board, and the stage shows this square of it.
const LEFT = 212;
const TOP = 330;
const SIDE = 2600;

type Box = readonly [left: number, top: number, right: number, bottom: number];

// Names of the files and where each one is on the board.
const PARTS = {
  bracoE: [708, 1489, 1139, 2374],
  bracoD: [1933, 1489, 2364, 2374],
  barriga: [1307, 1962, 1719, 2399],
  barriga_luz: [1323, 2010, 1696, 2327],
  corpo: [915, 1603, 2111, 2696],
  peito: [820, 1757, 2206, 2317],
  gola: [767, 1224, 2259, 2100],
  capacete: [759, 721, 2267, 1985],
  orelhaE: [777, 778, 1195, 1119],
  orelhaD: [1832, 772, 2253, 1119],
  brilho: [871, 727, 2156, 1289],
} satisfies Record<string, Box>;

interface FaceArt {
  visor: [string, Box];
  left: [string, Box];
  right: [string, Box];
  mouth: [string, Box];
}

const GREEN_VISOR: [string, Box] = ["verde_visor", [993, 904, 2032, 1816]];
const GREEN_MOUTH: [string, Box] = ["verde_boca", [1323, 1257, 1700, 1535]];

const FACES: Record<FaceName, FaceArt> = {
  calm: {
    visor: ["visor", [995, 907, 2030, 1819]],
    left: ["olhoE", [1171, 1196, 1254, 1326]],
    right: ["olhoD", [1770, 1196, 1853, 1326]],
    mouth: ["focinho", [1322, 1311, 1697, 1588]],
  },
  happy: {
    visor: ["feliz_visor", [992, 903, 2033, 1819]],
    left: ["feliz_olhoE", [1144, 1161, 1298, 1272]],
    right: ["feliz_olhoD", [1728, 1161, 1882, 1272]],
    mouth: ["feliz_boca", [1322, 1256, 1701, 1536]],
  },
  neutral: {
    visor: ["neutro_visor", [995, 902, 2032, 1819]],
    left: ["neutro_olhoE", [1242, 1208, 1306, 1384]],
    right: ["neutro_olhoD", [1696, 1207, 1760, 1383]],
    mouth: ["neutro_boca", [1427, 1467, 1604, 1534]],
  },
  sad: {
    visor: ["triste_visor", [993, 901, 2034, 1820]],
    left: ["triste_olhoE", [1178, 1406, 1316, 1485]],
    right: ["triste_olhoD", [1756, 1406, 1894, 1485]],
    mouth: ["triste_boca", [1328, 1461, 1703, 1738]],
  },
  scared: {
    visor: ["assustado_visor", [995, 902, 2033, 1819]],
    left: ["assustado_olhoE", [1187, 1130, 1368, 1338]],
    right: ["assustado_olhoD", [1638, 1133, 1843, 1336]],
    mouth: ["assustado_boca", [1322, 1311, 1697, 1588]],
  },
  green: {
    visor: GREEN_VISOR,
    left: ["verde_olhoE", [1145, 1162, 1297, 1271]],
    right: ["verde_olhoD", [1729, 1162, 1881, 1271]],
    mouth: GREEN_MOUTH,
  },
  money: {
    visor: GREEN_VISOR,
    left: ["dinheiro_olhoE", [1124, 1112, 1293, 1398]],
    right: ["dinheiro_olhoD", [1704, 1105, 1886, 1382]],
    mouth: GREEN_MOUTH,
  },
};

const COIN = 430;
const COIN_EDGE = 0.2269 * COIN;
const COIN_FROM = -620;
const COIN_TO = 1010;
const STEP = 1 / 120;

const x = (value: number) => `${((value - LEFT) / SIDE) * 100}%`;
const y = (value: number) => `${((value - TOP) / SIDE) * 100}%`;
const size = (value: number) => `${(value / SIDE) * 100}%`;
const move = (dx: number, dy: number) => `translate(${(dx / SIDE) * 100}%,${(dy / SIDE) * 100}%)`;

/** A screen going off: dark for a moment, fails once and comes back. */
function light(seconds: number): number {
  if (seconds < 0) return 1;
  if (seconds < 0.07) return 1 - seconds / 0.07;
  if (seconds < 0.5) return 0;
  if (seconds < 0.56) return 0.8;
  if (seconds < 0.64) return 0.1;
  return Math.min(1, 0.1 + (seconds - 0.64) / 0.14);
}

export type PigMood = Mood | "full";

export interface Pig {
  /** Moves the time forward and draws. */
  advance: (seconds: number) => void;
  play: (gesture: Gesture) => void;
  /** Calls received when the coin gets to the head. */
  dropCoin: (received: () => void) => void;
  /** Ends the coins that are in the air, for when nothing is moving. */
  landCoins: () => void;
  setMood: (mood: PigMood) => void;
  setGauge: (percent: number) => void;
  /** The resting pose, ready and still. */
  settle: () => void;
  look: (event: PointerEvent) => void;
  touch: (event: MouseEvent) => void;
  /** The faces that are not on screen. */
  loadFaces: () => void;
}

let pigs = 0;

/** Pigbot with the layers and movements of the approved prototype. */
export function createPig(stage: HTMLElement, mood: PigMood, gauge?: number): Pig {
  const glassId = `pigbot-glass-${pigs++}`;
  const hasGauge = gauge !== undefined;

  // Assembly, from back to front. Each group turns around its own point.
  function group(parent: HTMLElement, cx: number, cy: number) {
    const element = document.createElement("div");
    element.style.transformOrigin = `${x(cx)} ${y(cy)}`;
    parent.append(element);
    return element;
  }
  const waiting: [HTMLImageElement, string][] = [];
  function image(parent: HTMLElement, part: string, box: Box, later = false) {
    const element = new Image();
    element.alt = "";
    element.draggable = false;
    if (later) waiting.push([element, imageOf(part)]);
    else element.src = imageOf(part);
    Object.assign(element.style, {
      left: x(box[0]),
      top: y(box[1]),
      width: size(box[2] - box[0]),
      height: size(box[3] - box[1]),
    });
    parent.append(element);
  }
  const put = (parent: HTMLElement, part: keyof typeof PARTS) => image(parent, part, PARTS[part]);
  function loadFaces() {
    for (const [element, source] of waiting.splice(0)) element.src = source;
  }

  stage.replaceChildren();
  const coins = Array.from({ length: hasGauge ? 6 : 0 }, () => {
    const element = document.createElement("div");
    element.className = "coin";
    element.hidden = true;
    stage.append(element);
    const layers = ["moeda_lado", "moeda_lado", "moeda_frente"].map((part) => {
      const layer = new Image();
      layer.src = imageOf(part);
      layer.alt = "";
      layer.draggable = false;
      element.append(layer);
      return layer;
    });
    layers[0]!.style.borderRadius = "50%";
    return { element, layers, time: -1, received: () => {} };
  });
  const all = group(stage, 1512, 2696);
  const armLeft = group(all, 930, 1660);
  put(armLeft, "bracoE");
  const armRight = group(all, 2142, 1660);
  put(armRight, "bracoD");
  const trunk = group(all, 1512, 2400);
  put(trunk, "corpo");
  put(trunk, "peito");
  const collar = group(all, 1512, 1900);
  put(collar, "gola");
  const head = group(all, 1512, 1900);
  const earLeft = group(head, 1010, 960);
  put(earLeft, "orelhaE");
  const earRight = group(head, 2016, 960);
  put(earRight, "orelhaD");
  put(head, "capacete");
  put(head, "brilho");
  const visors = document.createElement("div");
  head.append(visors);
  const features = group(head, 1512, 1400);

  const faceOf = (of: PigMood): FaceName => (of === "full" ? "money" : of);
  const firstFace = faceOf(hasGauge ? goalMood(gauge) : mood);
  function face(name: FaceName) {
    const art = FACES[name];
    const later = name !== firstFace;
    const visor = document.createElement("div");
    visor.className = "visor";
    image(visor, ...art.visor, later);
    visors.append(visor);
    const parts = document.createElement("div");
    parts.hidden = true;
    features.append(parts);
    const centered = ([part, box]: [string, Box]) => {
      const element = group(parts, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2);
      image(element, part, box, later);
      return element;
    };
    return {
      visor,
      parts,
      left: centered(art.left),
      right: centered(art.right),
      mouth: centered(art.mouth),
    };
  }
  const faces: Record<FaceName, ReturnType<typeof face>> = {
    calm: face("calm"),
    happy: face("happy"),
    neutral: face("neutral"),
    sad: face("sad"),
    scared: face("scared"),
    green: face("green"),
    money: face("money"),
  };

  // The glass of the belly: level and number inside, shine on top.
  const belly = group(all, 1513, 2165);
  if (!hasGauge) belly.style.display = "none";
  else put(belly, "barriga");
  belly.insertAdjacentHTML(
    "beforeend",
    `<svg viewBox="1308 1962 410 405" style="position:absolute;left:${x(1308)};top:${y(1962)};width:${size(410)};height:${size(405)}"><defs><clipPath id="${glassId}"><ellipse cx="1513" cy="2164.5" rx="204" ry="201.5"/></clipPath></defs><g clip-path="url(#${glassId})"><path fill="#3f9fa2"/><path fill="#1f7f80"/><image href="${imageOf("moeda_frente")}" x="-125" y="-125" width="250" height="250" visibility="hidden"/></g><text x="1513" text-anchor="middle" fill="#e9f6f7"></text></svg>`,
  );
  if (hasGauge) put(belly, "barriga_luz");
  const [waveBack, waveFront] = belly.querySelectorAll<SVGPathElement>("g > path");
  const number = belly.querySelector("text")!;
  const jumpingCoin = belly.querySelector("g > image")!;

  let time = 0;
  let rest: PigMood = hasGauge ? goalMood(gauge) : mood;
  let goal = gauge ?? 0;
  let level = goal;
  let shake = 0;
  /** Seconds of the coin that jumps inside the belly. */
  let jump: number | null = null;
  let gesture: Gesture | null = null;
  let gestureTime = 0;
  let current: FaceName = "calm";
  let previous: FaceName | null = null;
  let closing = -1;
  let appeared = 0;
  /** True while the green goes up the visor. */
  let sweeping = false;
  let side = 1;
  let turn = 0;
  let winkLeft = 0;
  let winkRight = 0;
  let visorOff = -1;
  let bellyOff = -1;
  let blink = 2.2;
  let gaze = [0, 0] as [number, number];
  let gazeUntil = 0;
  let left = 0;

  const pose: Pose = { ...REST };
  const speed = Object.fromEntries(Object.keys(REST).map((key) => [key, 0])) as Pose;
  const channels = Object.keys(REST) as Channel[];

  function show(name: FaceName, sweep = false) {
    for (const other of Object.keys(faces) as FaceName[]) {
      const { visor, parts } = faces[other];
      visor.style.opacity = other === current ? "1" : "0";
      visor.style.clipPath = parts.style.clipPath = "";
      parts.hidden = !(sweep && other === current);
    }
    if (name !== firstFace) loadFaces();
    previous = sweep ? current : null;
    sweeping = sweep;
    visors.append(faces[name].visor);
    faces[name].parts.hidden = false;
    appeared = 0;
    current = name;
  }
  show(firstFace);
  appeared = 1;

  function start(name: Gesture) {
    gesture = name;
    gestureTime = 0;
  }

  function land(coin: (typeof coins)[number]) {
    coin.time = -1;
    const { received } = coin;
    coin.received = () => {};
    received();
  }

  function step(d: number) {
    for (const coin of coins) {
      if (coin.time < 0 || (coin.time += d) <= FALL) continue;
      start("receive");
      land(coin);
      if (jump === null) jump = -0.3;
      else if (jump > 0.35) jump = -0.001;
      playCoin(true);
    }
    time += d;
    appeared = Math.min(1, appeared + d / (sweeping ? 0.42 : 0.2));
    if (jump === null) level += (goal - level) * Math.min(1, d * 3.2);
    else {
      const before = jump;
      jump += d;
      if (before < 0 && jump >= 0) playCoin(false);
      if (jump > 0.95) jump = null;
    }
    if (visorOff >= 0 && (visorOff += d) > 0.85) visorOff = -1;
    if (bellyOff >= 0 && (bellyOff += d) > 0.85) bellyOff = -1;
    if (Math.abs(goal - level) < 0.05) level = goal;
    const agitation = Math.min(1, Math.abs(speed.y) / 900 + Math.abs(goal - level) / 12);
    shake += (agitation - shake) * Math.min(1, d * 5);

    if (gesture && (gestureTime += d) > GESTURES[gesture].seconds) {
      gesture = gesture === "receive" && goal === 100 ? "celebrate" : null;
      gestureTime = 0;
    }
    const playing = gesture && GESTURES[gesture];
    const target: Pose = {
      ...REST,
      ...(playing ? playing.pose(gestureTime, side) : MOODS[rest](time)),
    };
    const wanted = !playing
      ? faceOf(rest)
      : playing.face === "keep"
        ? current
        : (playing.face?.(gestureTime, goal === 100) ?? "happy");
    if (wanted !== current && wanted === "green") {
      show("green", true);
      closing = -1;
    }
    // To change the face, it closes the eyes and opens them with the new one.
    if (wanted !== current && closing < 0) closing = 0;
    if (closing >= 0) {
      closing += d;
      target.ey = 0.02;
      if (closing > 0.1) {
        if (wanted !== current) {
          show(wanted);
          pose.ey = 0.05;
          speed.ey = 0;
          pose.ex = 1.1;
        }
        closing = -1;
      }
    }
    if (time > blink + 0.13) blink = time + 2 + ((time * 7919) % 1) * 2.6;
    const blinks = current === "calm" || current === "neutral" || current === "sad";
    const blinking = time > blink && closing < 0 && gesture !== "wait" && blinks;
    if (blinking) target.ey = 0.06;
    if (time < gazeUntil && (!gesture || gesture === "touch" || gesture === "ear")) {
      const [gx, gy] = gaze;
      target.fx = gx * 48;
      target.fy = gy * 40;
      target.cr += gx * 8;
      target.cx += gx * 46;
      target.cy += gy * (gy > 0 ? 26 : 18);
      target.rot += gx * 2;
      target.oE += gx * 4 - gy * 3;
      target.oD += -gx * 4 - gy * 3;
    }
    if (time < winkLeft) {
      target.pE = 0.05;
      target.cr += 3;
    }
    if (time < winkRight) {
      target.pD = 0.05;
      target.cr -= 3;
    }
    for (const key of channels) {
      const [stiffness, damping] = SPRINGS[key];
      const hurry = (blinking || closing >= 0) && key === "ey" ? 6 : 1;
      const pull = (target[key] - pose[key]) * stiffness * hurry;
      speed[key] += (pull - speed[key] * damping * Math.sqrt(hurry)) * d;
      pose[key] += speed[key] * d;
    }
  }

  function drawGauge() {
    const shown = Math.round(level);
    const surface = 2367 - 4.05 * level;
    const height = level > 0.5 && level < 99.6 ? 5 + 13 * shake : 0;
    const slope = Math.tan((-(pose.rot + speed.rot * 0.05) * Math.PI) / 180);
    const water = (phase: number, dy: number) => {
      let d = "M1300 2380";
      for (let px = 1300; px <= 1726; px += 14) {
        const py = surface + dy + (px - 1513) * slope + height * Math.sin(px / 62 + phase);
        d += `L${px} ${py.toFixed(1)}`;
      }
      return `${d}L1726 2380Z`;
    };
    waveFront!.setAttribute("d", water(time * 2.6, 0));
    waveBack!.setAttribute("d", height ? water(time * 2.1 + 1.6, -13) : "");
    const font = shown > 99 ? 138 : 176;
    number.textContent = `${shown}%`;
    number.style.font = `500 ${font}px "Bitcount Prop Single", monospace`;
    number.setAttribute("y", String(2165 + font * 0.33));
    // The coin goes up, turns and comes down inside the glass, and then the number comes back.
    const k = jump === null || jump < 0 ? -1 : jump / 0.95;
    jumpingCoin.setAttribute("visibility", k < 0 ? "hidden" : "visible");
    if (k >= 0) {
      const spin = Math.cos(k * Math.PI * 4);
      const width = Math.sign(spin || 1) * Math.max(0.16, Math.abs(spin));
      const up = 2500 - 350 * 4 * k * (1 - k);
      jumpingCoin.setAttribute("transform", `translate(1513 ${up}) scale(${width} 1)`);
    }
    number.style.opacity = String((jump === null ? 1 : 0) * light(bellyOff));
  }

  function drawFace() {
    const q = pose;
    const visor = faces[current].visor.style;
    visor.opacity = sweeping ? "1" : String(appeared);
    if (sweeping && previous) {
      const eased = appeared * appeared * (3 - 2 * appeared);
      const line = ((895 + 931 * (1 - eased) - TOP) / SIDE) * 100;
      visor.clipPath = faces[current].parts.style.clipPath = `inset(${line}% 0 0 0)`;
      faces[previous].parts.style.clipPath = `inset(0 0 ${100 - line}% 0)`;
    }
    if (appeared === 1) {
      for (const other of Object.keys(faces) as FaceName[]) {
        if (other === current) continue;
        faces[other].visor.style.opacity = "0";
        faces[other].parts.hidden = true;
      }
      if (sweeping) visor.clipPath = faces[current].parts.style.clipPath = "";
      sweeping = false;
      previous = null;
    }
    const open = `scale(${q.ex},${Math.max(0.04, q.ey)})`;
    const mouth = q.foc * Math.min(1, 0.55 + q.ey * 0.45);
    for (const name of previous ? [current, previous] : [current]) {
      const spin = name === "scared" ? time * 260 : 0;
      const { mouth: snout, left: eyeLeft, right: eyeRight } = faces[name];
      snout.style.transform = `${move(q.fx * 0.35, q.fy * 0.3)} scale(${q.foc},${mouth})`;
      eyeLeft.style.transform = `scale(1,${Math.max(0.16, q.pE)}) ${open} rotate(${-spin}deg)`;
      eyeRight.style.transform = `scale(1,${Math.max(0.16, q.pD)}) ${open} rotate(${spin}deg)`;
    }
    const faceLight = light(visorOff);
    features.style.opacity = String(faceLight);
    visors.style.filter = faceLight < 1 ? `brightness(${0.3 + 0.7 * faceLight})` : "";
    const bellyLight = light(bellyOff);
    belly.style.filter = bellyLight < 1 ? `brightness(${0.35 + 0.65 * bellyLight})` : "";
  }

  /** The face and the drawn edge of the coin; strips of the edge give it thickness as it turns. */
  function drawCoins() {
    for (const { element, layers, time: falling } of coins) {
      element.hidden = falling < 0;
      if (falling < 0) continue;
      const k = falling / FALL;
      const angle = Math.PI * 4.5 * (1 - (1 - k) * (1 - k) * 0.35 - (1 - k) * 0.65);
      const [cos, sin] = [Math.cos(angle), Math.sin(angle)];
      const width = COIN * Math.abs(cos);
      const edge = COIN_EDGE * Math.abs(sin);
      const offset = (edge / 2) * Math.sign(sin * cos || 1);
      const unit = stage.clientWidth / SIDE;
      element.style.left = x(1512);
      element.style.top = y(COIN_FROM + (COIN_TO - COIN_FROM) * k * k);
      element.style.transform = `rotate(${14 * (1 - k)}deg)`;
      const strips = [
        [width, -offset],
        [edge, 0],
        [width, offset],
      ] as const;
      strips.forEach(([wide, at], index) =>
        Object.assign(layers[index]!.style, {
          width: `${wide * unit}px`,
          height: `${COIN * unit}px`,
          left: `${at * unit}px`,
          top: "0",
        }),
      );
    }
  }

  function draw() {
    const q = pose;
    all.style.transform = `${move(0, q.y)} rotate(${q.rot}deg) scale(${1 - q.sq * 0.7},${1 + q.sq})`;
    collar.style.transform = `${move(q.cx * 0.4, q.cy * 0.5)} rotate(${q.cr * 0.5}deg)`;
    head.style.transform = `${move(q.cx, q.cy)} rotate(${q.cr}deg)`;
    const earL = Math.abs(q.oE) * 3.2;
    const earR = Math.abs(q.oD) * 3.2;
    earLeft.style.transform = `${move(earL, earL * 0.7)} rotate(${q.oE}deg)`;
    earRight.style.transform = `${move(-earR, earR * 0.7)} rotate(${-q.oD}deg)`;
    const shoulder = (angle: number) => Math.max(0, Math.min(1, (angle - 30) / 110));
    const [armL, armR] = [shoulder(q.bE), shoulder(q.bD)];
    armLeft.style.transform = `${move(-90 * armL, 40 * armL)} rotate(${q.bE}deg)`;
    armRight.style.transform = `${move(90 * armR, 40 * armR)} rotate(${-q.bD}deg)`;
    belly.style.transform = move(q.cx * 0.2, q.cy * 0.25);
    features.style.transform = `${move(q.fx, q.fy)} rotate(${q.ft}deg)`;
    if (hasGauge) drawGauge();
    drawFace();
    drawCoins();
  }

  function settle() {
    gesture = null;
    closing = -1;
    jump = null;
    time = 0;
    level = goal;
    show(faceOf(rest));
    for (let i = 0; i < 60; i++) step(STEP);
    shake = 0;
    appeared = 1;
    draw();
  }

  /** Less than 1 is inside the part. min is the smallest target, in pixels. */
  function distance(element: HTMLElement, px: number, py: number, min = 40) {
    const box = (element.querySelector("img") ?? element).getBoundingClientRect();
    const width = Math.max(min, box.width + 10) / 2;
    const height = Math.max(min, box.height + 10) / 2;
    return Math.hypot(
      (px - box.left - box.width / 2) / width,
      (py - box.top - box.height / 2) / height,
    );
  }

  /** Each part reacts in its own way. */
  function touch(event: MouseEvent) {
    if (!event.detail) return start("touch");
    const { clientX: px, clientY: py } = event;
    const { left: eyeLeft, right: eyeRight, mouth, visor } = faces[current];
    const near = [
      { at: distance(eyeLeft, px, py, 30), react: () => (winkLeft = time + 0.9) },
      { at: distance(eyeRight, px, py, 30), react: () => (winkRight = time + 0.9) },
      { at: distance(mouth, px, py, 30), react: () => start("sneeze") },
    ].sort((a, b) => a.at - b.at)[0]!;
    if (near.at < 1) near.react();
    else if (hasGauge && distance(belly, px, py, 0) < 1) bellyOff = 0;
    else if (distance(visor, px, py, 0) < 1) visorOff = 0;
    else if (distance(earLeft, px, py) < 1) {
      side = -1;
      start("ear");
    } else if (distance(earRight, px, py) < 1) {
      side = 1;
      start("ear");
    } else start(turn++ % 2 ? "tickle" : "wave");
  }

  function look(event: PointerEvent) {
    const box = stage.getBoundingClientRect();
    if (!box.width) return;
    const dx = (event.clientX - box.left) / box.width - 0.5;
    const dy = (event.clientY - box.top) / box.height - 0.4;
    const far = Math.max(1, Math.hypot(dx, dy) / 0.5);
    gaze = [(dx / far) * 2, (dy / far) * 2];
    gazeUntil = time + (event.pointerType === "mouse" ? 5 : 2.5);
  }

  draw();
  return {
    advance(seconds) {
      for (left += Math.min(0.1, seconds); left >= STEP; left -= STEP) step(STEP);
      draw();
    },
    play: start,
    dropCoin(received) {
      const coin = coins.find((one) => one.time < 0);
      if (!coin) return received();
      coin.time = 0;
      coin.received = received;
      if (gesture !== "receive") start("wait");
    },
    landCoins() {
      for (const coin of coins) if (coin.time >= 0) land(coin);
    },
    setMood: (next) => (rest = next),
    setGauge(percent) {
      goal = percent;
      rest = goalMood(percent);
      shake = 1;
    },
    settle,
    look,
    touch,
    loadFaces,
  };
}
