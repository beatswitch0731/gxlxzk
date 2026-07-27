var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __export = (target, all) => {
  for (var name in all)
    __defProp(target, name, { get: all[name], enumerable: true });
};
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toCommonJS = (mod) => __copyProps(__defProp({}, "__esModule", { value: true }), mod);

// src/features/maps/starfall-valley/progression.ts
var progression_exports = {};
__export(progression_exports, {
  activateStarfallLeyline: () => activateStarfallLeyline,
  getActiveStarfallLeylineCount: () => getActiveStarfallLeylineCount,
  isStarfallBossGateOpen: () => isStarfallBossGateOpen,
  isStarfallLeylineNode: () => isStarfallLeylineNode
});
module.exports = __toCommonJS(progression_exports);

// src/features/maps/starfall-valley/config.ts
var STARFALL_REQUIRED_LEYLINES = 2;
var STARFALL_BOSS = "SHOGUN" /* SHOGUN */;
var STARFALL_ANCHORS = {
  spawn: { x: 32, y: 34 },
  hub: { x: 55, y: 56 },
  pineLeyline: { x: 92, y: 34 },
  waterLeyline: { x: 49, y: 111 },
  steleLeyline: { x: 137, y: 82 },
  ascensionCourt: { x: 100, y: 100 },
  bossStaging: { x: 137, y: 137 },
  bossGate: { x: 151, y: 151 },
  boss: { x: 168, y: 168 }
};
var STARFALL_REGIONS = [
  {
    id: "returning-slope",
    name: "\u5F52\u5BA2\u5761",
    purpose: "SPAWN",
    tile: STARFALL_ANCHORS.spawn,
    hint: "\u98DE\u5347\u8005\u5760\u843D\u4E4B\u5904\uFF0C\u6CBF\u6696\u8272\u571F\u8DEF\u53EF\u89C1\u8425\u706B\u70DF\u67F1\u3002"
  },
  {
    id: "cloud-return-camp",
    name: "\u5F52\u4E91\u8425\u5730",
    purpose: "HUB",
    tile: STARFALL_ANCHORS.hub,
    hint: "\u7B2C\u4E00\u5904\u7A33\u5B9A\u8865\u7ED9\u70B9\uFF0C\u4E5F\u662F\u4E09\u6761\u63A2\u7D22\u8DEF\u7EBF\u7684\u5C94\u53E3\u3002"
  },
  {
    id: "pine-listening-ridge",
    name: "\u542C\u677E\u5CAD",
    purpose: "LEYLINE",
    tile: STARFALL_ANCHORS.pineLeyline,
    hint: "\u5317\u5CAD\u5251\u75D5\u9635\u773C\uFF1B\u5C71\u810A\u3001\u677E\u6797\u4E0E\u6B8B\u5251\u6307\u5411\u6B64\u5730\u3002"
  },
  {
    id: "reflection-ferry",
    name: "\u7167\u6C34\u6E21",
    purpose: "LEYLINE",
    tile: STARFALL_ANCHORS.waterLeyline,
    hint: "\u6E56\u5CB8\u6C34\u7B26\u9635\u773C\uFF1B\u82A6\u82C7\u3001\u6728\u6808\u548C\u6C34\u5149\u6784\u6210\u8FD1\u8DEF\u3002"
  },
  {
    id: "hidden-stele-wood",
    name: "\u85CF\u7891\u6797",
    purpose: "LEYLINE",
    tile: STARFALL_ANCHORS.steleLeyline,
    hint: "\u4E1C\u6797\u7891\u9635\uFF1B\u7834\u788E\u77F3\u9636\u548C\u7B26\u706F\u628A\u73A9\u5BB6\u5F15\u5411\u9057\u8FF9\u3002"
  },
  {
    id: "starfall-court",
    name: "\u9668\u661F\u5EAD",
    purpose: "EXIT",
    tile: STARFALL_ANCHORS.ascensionCourt,
    hint: "\u672C\u754C\u540E\u671F\u98DE\u5347\u70B9\uFF0C\u672A\u5B8C\u6210\u5386\u7EC3\u65F6\u53EA\u4F5C\u4E3A\u8FDC\u666F\u5730\u6807\u3002"
  },
  {
    id: "sunken-star-marsh",
    name: "\u6C89\u661F\u6CFD",
    purpose: "BOSS",
    tile: STARFALL_ANCHORS.boss,
    hint: "\u8150\u5316\u6C34\u8109\u7684\u7EC8\u70B9\uFF1B\u5524\u9192\u4EFB\u610F\u4E24\u5904\u9635\u773C\u540E\u5C01\u95E8\u624D\u4F1A\u89E3\u9664\u3002"
  }
];
var STARFALL_MAIN_ROUTES = [
  [STARFALL_ANCHORS.spawn, { x: 42, y: 42 }, STARFALL_ANCHORS.hub],
  [STARFALL_ANCHORS.hub, { x: 70, y: 45 }, STARFALL_ANCHORS.pineLeyline],
  [STARFALL_ANCHORS.hub, { x: 49, y: 79 }, STARFALL_ANCHORS.waterLeyline],
  [STARFALL_ANCHORS.hub, { x: 83, y: 65 }, { x: 111, y: 71 }, STARFALL_ANCHORS.steleLeyline],
  [STARFALL_ANCHORS.waterLeyline, { x: 78, y: 127 }, STARFALL_ANCHORS.bossStaging],
  [STARFALL_ANCHORS.steleLeyline, { x: 139, y: 106 }, STARFALL_ANCHORS.bossStaging],
  [STARFALL_ANCHORS.hub, { x: 79, y: 81 }, STARFALL_ANCHORS.ascensionCourt],
  [STARFALL_ANCHORS.bossStaging, STARFALL_ANCHORS.bossGate, STARFALL_ANCHORS.boss]
];
var STARFALL_BOSS_GATE_TILES = (() => {
  const tiles = [];
  const center = STARFALL_ANCHORS.bossGate;
  for (let y = -3; y <= 3; y++) {
    for (let x = -3; x <= 3; x++) {
      if (x * x + y * y <= 10) tiles.push({ x: center.x + x, y: center.y + y });
    }
  }
  return tiles;
})();

// src/features/maps/starfall-valley/progression.ts
var NODE_PREFIX = "starfall_node_";
var BOSS_PREFIX = "starfall_boss_";
var isStarfallLeylineNode = (entity) => entity.subtype === "SPIRIT_CONSOLE" /* SPIRIT_CONSOLE */ && entity.id.startsWith(NODE_PREFIX);
var getActiveStarfallLeylineCount = (props) => props.filter((prop) => isStarfallLeylineNode(prop) && prop.swordArrayActive).length;
var isStarfallBossGateOpen = (props) => getActiveStarfallLeylineCount(props) >= STARFALL_REQUIRED_LEYLINES;
var activateStarfallLeyline = (props, node, map) => {
  if (!isStarfallLeylineNode(node)) {
    return {
      activated: false,
      activeCount: getActiveStarfallLeylineCount(props),
      requiredCount: STARFALL_REQUIRED_LEYLINES,
      bossGateOpened: isStarfallBossGateOpen(props)
    };
  }
  const activated = !node.swordArrayActive;
  node.swordArrayActive = true;
  node.customState = "AWAKENED";
  node.shrineUsed = true;
  const activeCount = getActiveStarfallLeylineCount(props);
  const bossGateOpened = activeCount >= STARFALL_REQUIRED_LEYLINES;
  if (bossGateOpened) {
    STARFALL_BOSS_GATE_TILES.forEach(({ x, y }) => {
      if (map[y]?.[x] !== void 0) map[y][x] = "DIRT_PATH" /* DIRT_PATH */;
    });
    props.filter((prop) => prop.id.startsWith(BOSS_PREFIX)).forEach((prop) => {
      prop.locked = false;
      prop.customState = "UNSEALED";
    });
  }
  return {
    activated,
    activeCount,
    requiredCount: STARFALL_REQUIRED_LEYLINES,
    bossGateOpened
  };
};
// Annotate the CommonJS export names for ESM import in node:
0 && (module.exports = {
  activateStarfallLeyline,
  getActiveStarfallLeylineCount,
  isStarfallBossGateOpen,
  isStarfallLeylineNode
});
