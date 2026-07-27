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

// src/features/maps/starfall-valley/generateStarfallValley.ts
var generateStarfallValley_exports = {};
__export(generateStarfallValley_exports, {
  generateStarfallValley: () => generateStarfallValley
});
module.exports = __toCommonJS(generateStarfallValley_exports);

// configs/skills/samurai.ts
var SAMURAI_SKILLS = [
  {
    id: "s1",
    name: "\u58A8\u6D41\xB7\u65AD\u7A7A",
    description: "\u6325\u51FA\u5E26\u6709\u6C34\u58A8\u5251\u6C14\u7684\u5706\u65A9\uFF0C\u9020\u6210 280% \u4F24\u5BB3\u5E76\u6E05\u9664\u5F39\u5E55\u3002",
    cooldown: 4e3,
    unlockLevel: 1,
    icon: "sword"
  },
  {
    id: "s2",
    name: "\u5FA1\u5251\xB7\u5343\u673A",
    description: "\u53EC\u5524 5 \u628A\u7075\u4F53\u98DE\u5251\u5411\u5916\u87BA\u65CB\u6269\u6563\uFF0C\u7A7F\u900F\u6CBF\u9014\u654C\u4EBA\u3002",
    cooldown: 8e3,
    unlockLevel: 3,
    icon: "zap"
  },
  {
    id: "s3",
    name: "\u98CE\u795E\u817F",
    description: "\u5316\u4F5C\u75BE\u98CE\u5411\u524D\u7A81\u8FDB\uFF0C\u5E76\u5728\u8DEF\u5F84\u4E0A\u7559\u4E0B\u5207\u5272\u771F\u7A7A\u3002",
    cooldown: 6e3,
    unlockLevel: 5,
    icon: "wind"
  },
  {
    id: "s4",
    name: "\u7EDD\u6280\xB7\u5239\u90A3\u82B3\u534E",
    description: "\u3010\u65F6\u505C\u65A9\u3011\u4E07\u7269\u9759\u6B62\u3002\u8FDB\u5165\u9ED1\u767D\u9886\u57DF\uFF0C\u671F\u95F4\u51B2\u523A\u65E0\u51B7\u5374\u3002\u7A7F\u8FC7\u654C\u4EBA\u5C06\u65BD\u52A0\u3010\u6B7B\u7EBF\u3011\u3002\u7EB3\u5200\u65F6\u5F15\u7206\u6240\u6709\u6B7B\u7EBF\uFF0C\u9020\u6210\u6B21\u5143\u5D29\u574F\u4F24\u5BB3\u3002",
    cooldown: 25e3,
    unlockLevel: 7,
    icon: "moon"
  }
];

// configs/skills/mage.ts
var MAGE_SKILLS = [
  {
    id: "x1",
    name: "\u5B9A\u9B42\u5492",
    description: "\u3010\u84C4\u529B\u3011\u6309\u4F4F\u6301\u7EED\u53D1\u5C04\u7B26\u5492\u6807\u8BB0\u654C\u4EBA\uFF0C\u677E\u5F00\u5F15\u7206\u6240\u6709\u6807\u8BB0\u76EE\u6807\u9020\u6210\u8FDE\u9501\u4F24\u5BB3\u3002",
    cooldown: 300,
    unlockLevel: 1,
    icon: "scroll"
  },
  {
    id: "x2",
    name: "\u795E\u7F57\u5929\u5F81",
    description: "\u3010\u7784\u51C6\u3011\u6309\u4F4F\u9009\u62E9\u76EE\u6807\u533A\u57DF\uFF0C\u677E\u5F00\u91CA\u653E\u91CD\u529B\u6F29\u6DA1\u5E76\u89E6\u53D1\u81EA\u8EAB\u65A5\u529B\u6CE2\u51FB\u9000\u654C\u4EBA\u3002",
    cooldown: 8e3,
    unlockLevel: 3,
    icon: "wind"
  },
  {
    id: "x3",
    name: "\u661F\u843D\u865A\u7A7A\u5370",
    description: "\u3010\u53EC\u5524\u3011\u53EC\u5524\u865A\u7A7A\u88C2\u9699\uFF0C3\u9636\u6BB5\u6F14\u53D8\uFF1A\u5F00\u542F\u2192\u5F15\u529B\u5438\u9644\u2192\u6BC1\u706D\u7206\u70B8\u3002",
    cooldown: 12e3,
    unlockLevel: 5,
    icon: "magnet"
  },
  {
    id: "x4",
    name: "\u5730\u7206\u5929\u661F",
    description: "\u3010\u7EDD\u6280\u3011\u5236\u9020\u9ED1\u8272\u5947\u70B9\uFF0C\u5438\u9644\u5168\u5C4F\u654C\u4EBA\u5C01\u5370\u4E8E\u5DE8\u5CA9\u7403\u4F53\u5185\uFF0C\u968F\u540E\u5F15\u53D1\u6BC1\u706D\u6027\u5D29\u574F\u3002",
    cooldown: 35e3,
    unlockLevel: 9,
    icon: "globe"
  }
];

// configs/skills/gunner.ts
var GUNNER_SKILLS = [
  {
    id: "g1",
    name: "\u7535\u78C1\u5957\u7D22",
    description: "\u6295\u63B7\u529B\u573A\u9677\u9631\uFF0C\u5C06\u654C\u4EBA\u5F3A\u884C\u5438\u9644\u81F3\u4E2D\u5FC3\u5E76\u7729\u6655\u3002",
    cooldown: 8e3,
    unlockLevel: 3,
    icon: "zap"
  },
  {
    id: "g2",
    name: "\u4EA1\u547D\u8FDE\u5C04",
    description: "\u6247\u5F62\u8FDE\u53D1 12 \u679A\u91CD\u578B\u5B50\u5F39\uFF0C\u6E05\u7A7A\u524D\u65B9\u533A\u57DF\u3002",
    cooldown: 6e3,
    unlockLevel: 5,
    icon: "crosshair"
  },
  {
    id: "g3",
    name: "TNT \u5FEB\u9012",
    description: "\u6295\u63B7\u6EDA\u52A8\u7684\u70B8\u836F\u6876\uFF0C\u5F15\u53D1\u6BC1\u706D\u6027\u5927\u7206\u70B8\u3002",
    cooldown: 12e3,
    unlockLevel: 7,
    icon: "bomb"
  },
  {
    id: "g4",
    name: "\u5348\u65F6\u5DF2\u5230",
    description: "\u6807\u8BB0\u5C4F\u5E55\u5185\u6240\u6709\u654C\u4EBA\uFF0C\u4E00\u79D2\u540E\u9020\u6210 320% \u7684\u81F4\u547D\u4F24\u5BB3\u3002",
    cooldown: 15e3,
    unlockLevel: 9,
    icon: "skull"
  }
];

// configs/upgrades/shared.ts
var SHARED_UPGRADES = [
  {
    id: "dmg_boost",
    name: "\u5F3A\u5316\u5408\u91D1",
    description: "\u4F24\u5BB3 +20%",
    rarity: "COMMON",
    icon: "sword",
    apply: (m) => m.damageMult += 0.2
  },
  {
    id: "speed_boost",
    name: "\u8D5B\u535A\u4E49\u80A2",
    description: "\u79FB\u52A8\u901F\u5EA6 +15%",
    rarity: "COMMON",
    icon: "wind",
    apply: (m) => m.speedMult += 0.15
  },
  {
    id: "hp_boost",
    name: "\u7EB3\u7C73\u5916\u58F3",
    description: "\u6700\u5927\u751F\u547D +30% \u5E76\u5B8C\u5168\u56DE\u590D",
    rarity: "RARE",
    icon: "shield",
    stat: "maxHp",
    apply: (m) => m.maxHpMult += 0.3
  },
  {
    id: "glass_cannon",
    name: "\u73BB\u7483\u5927\u70AE",
    description: "\u4F24\u5BB3 +100%, \u6700\u5927\u751F\u547D -50%",
    rarity: "LEGENDARY",
    icon: "sword",
    apply: (m) => {
      m.damageMult += 1;
      m.maxHpMult *= 0.5;
    }
  },
  {
    id: "ricochet_rounds",
    name: "\u8DF3\u5F39\u8BA1\u7B97",
    description: "\u5B50\u5F39\u547D\u4E2D\u540E\u5F39\u5C04 1 \u6B21",
    rarity: "RARE",
    icon: "copy",
    apply: (m) => m.ricochetCount = (m.ricochetCount || 0) + 1
  }
];

// configs/upgrades/samurai.ts
var SAMURAI_UPGRADES = [
  // Common / Stat Tweaks
  {
    id: "blade_hone",
    name: "\u540D\u5200\u7814\u78E8",
    description: "\u653B\u51FB\u8303\u56F4 +20%",
    rarity: "COMMON",
    icon: "sword",
    classSpecific: "SAMURAI" /* SAMURAI */,
    apply: (m) => m.rangeMult = (m.rangeMult || 1) + 0.2
  },
  {
    id: "lightweight_grip",
    name: "\u8F7B\u91CF\u5316\u5200\u67C4",
    description: "\u653B\u51FB\u901F\u5EA6 +15%",
    rarity: "COMMON",
    icon: "wind",
    classSpecific: "SAMURAI" /* SAMURAI */,
    apply: (m) => m.fireRateMult = (m.fireRateMult || 1) * 0.85
    // Lower delay = faster
  },
  {
    id: "zanshin",
    name: "\u6B8B\u5FC3 (\u683C\u6321)",
    description: "15% \u51E0\u7387\u5B8C\u5168\u683C\u6321\u4F24\u5BB3\u5E76\u53CD\u51FB",
    rarity: "RARE",
    icon: "shield",
    classSpecific: "SAMURAI" /* SAMURAI */,
    apply: (m) => m.blockChance = (m.blockChance || 0) + 0.15
  },
  {
    id: "kendo_sweetspot",
    name: "\u5251\u9053 (\u5251\u6C14)",
    description: "\u5200\u5C16(\u5916\u570820%)\u9020\u6210 200% \u66B4\u51FB\u4F24\u5BB3",
    rarity: "EPIC",
    icon: "crosshair",
    classSpecific: "SAMURAI" /* SAMURAI */,
    maxStacks: 1,
    apply: (m) => m.hasSweetSpot = true
  }
];
var SAMURAI_EVOLUTIONS = [
  // S1: Dash Branches (skillSlot: 0)
  {
    id: "shadow_echo",
    name: "\u5F71\xB7\u53CC\u751F (Shadow)",
    description: "\u3010S1\u5206\u652F\u3011\u51B2\u523A\u7559\u4E0B\u6B8B\u5F71\uFF0C\u5E76\u57283\u79D2\u5185\u53EF\u518D\u6B21\u6FC0\u6D3B\u56DE\u5230\u6B8B\u5F71\u4F4D\u7F6E\u3002",
    rarity: "LEGENDARY",
    icon: "users",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 0,
    maxStacks: 1,
    apply: (m) => m.shadowEcho = true
  },
  {
    id: "ink_rider",
    name: "\u58A8\xB7\u8E0F\u6D6A (Surfer)",
    description: "\u3010S1\u5206\u652F\u3011\u51B2\u523A\u53D8\u4E3A\u6301\u7EED\u8E0F\u6D6A\u72B6\u6001\uFF0C\u79FB\u52A8\u901F\u5EA6\u5927\u5E45\u63D0\u5347\u5E76\u649E\u51FB\u654C\u4EBA\u3002",
    rarity: "LEGENDARY",
    icon: "wind",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 0,
    maxStacks: 1,
    apply: (m) => m.inkRider = true
  },
  // S2: Spirit Blades Branches (skillSlot: 1)
  {
    id: "star_array",
    name: "\u5FA1\u5251\xB7\u5251\u9635\u4E94\u884C (Star Array)",
    description: "\u3010S2\u5206\u652F\u3011\u6295\u63B7\u76845\u628A\u5251\u4F1A\u5F62\u6210\u5251\u9635\uFF0C\u7528\u5251\u6CE2\u8FDE\u63A5\uFF0C\u9501\u5B9A5\u79D2\u3002\u9635\u5185\u654C\u4EBA\u53D740%\u4F24\u5BB3\uFF0C\u89E6\u6CE2\u53CC\u500D\u3002",
    rarity: "LEGENDARY",
    icon: "star",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 1,
    maxStacks: 1,
    apply: (m) => m.starArray = true
  },
  {
    id: "mind_blade",
    name: "\u5FA1\u5251\xB7\u6D41\u5149\u968F\u5FC3 (Mind Blade)",
    description: "\u3010S2\u5206\u652F\u3011\u957F\u6309\u6280\u80FD\u952E\u53EF\u4EE4\u63D2\u5730\u7684\u5251\u817E\u7A7A\u8DDF\u968F\u9F20\u6807\u79FB\u52A8\uFF0C\u5982\u81C2\u4F7F\u6307\u3002",
    rarity: "LEGENDARY",
    icon: "move",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 1,
    maxStacks: 1,
    apply: (m) => m.mindBlade = true
  },
  // S3: Dragon Ascent Branches (skillSlot: 2)
  {
    id: "wind_god",
    name: "\u79D8\u5251\xB7\u98CE\u795E (Tornado)",
    description: "\u3010S3\u5206\u652F\u3011\u5347\u9F99\u65A9\u5316\u4E3A\u5DE8\u5927\u7684\u98CE\u66B4\uFF0C\u6301\u7EED\u5438\u9644\u5E76\u5207\u5272\u5468\u56F4\u654C\u4EBA\u3002",
    rarity: "LEGENDARY",
    icon: "wind",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 2,
    maxStacks: 1,
    apply: (m) => m.windGod = true
  },
  {
    id: "thunder_god",
    name: "\u79D8\u5251\xB7\u96F7\u795E (Thunder)",
    description: "\u3010S3\u5206\u652F\u3011\u5347\u9F99\u65A9\u4F34\u968F\u843D\u96F7\uFF0C\u5BF9\u5927\u8303\u56F4\u654C\u4EBA\u9020\u6210\u77AC\u95F4\u7206\u53D1\u4F24\u5BB3\u4E0E\u7729\u6655\u3002",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 2,
    maxStacks: 1,
    apply: (m) => m.thunderGod = true
  },
  // S4: Ultimate Branches (skillSlot: 3)
  {
    id: "ink_landscape",
    name: "\u7EDD\u666F\xB7\u6C34\u58A8\u6C5F\u5C71",
    description: "\u3010S4\u5206\u652F\u3011\u5C55\u5F00\u6C34\u58A8\u5C71\u6C34\u9886\u57DF\uFF0C\u8FDF\u6EDE\u5E76\u6301\u7EED\u6740\u4F24\u8303\u56F4\u5185\u654C\u4EBA\uFF0C\u6700\u540E\u6536\u5377\u9020\u6210\u7EC8\u7ED3\u4F24\u5BB3\u3002",
    rarity: "LEGENDARY",
    icon: "image",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 3,
    maxStacks: 1,
    apply: (m) => m.inkLandscape = true
  },
  // [REMOVED] sword_tomb - User Request
  {
    id: "heavenly_sword",
    name: "\u7EDD\u666F\xB7\u5929\u5251\u964D\u4E34",
    description: "\u3010S4\u5206\u652F\u3011\u805A\u96C6\u4E07\u5251\u5316\u4E3A\u4E00\u67C4\u5DE8\u578B\u5929\u5251\uFF0C\u8DDF\u968F\u9F20\u6807\u78BE\u788E\u8DEF\u5F84\u4E0A\u7684\u4E00\u5207\u3002\u6301\u7EED\u671F\u95F4\u65E0\u654C\u3002",
    rarity: "LEGENDARY",
    icon: "sword",
    classSpecific: "SAMURAI" /* SAMURAI */,
    skillSlot: 3,
    maxStacks: 1,
    apply: (m) => m.heavenlySword = true
  }
];

// configs/upgrades/mage.ts
var MAGE_UPGRADES = [
  // Common
  {
    id: "talisman_multi",
    name: "\u7B26\u7B93\u500D\u589E",
    description: "\u7B26\u5492\u6570\u91CF +1",
    rarity: "COMMON",
    icon: "copy",
    classSpecific: "MAGE" /* MAGE */,
    apply: (m) => m.extraProjectiles = (m.extraProjectiles || 0) + 1
  },
  {
    id: "cosmic_insight",
    name: "\u5B87\u5B99\u6D1E\u89C1",
    description: "\u6280\u80FD\u51B7\u5374\u7F29\u77ED 15%",
    rarity: "COMMON",
    icon: "clock",
    classSpecific: "MAGE" /* MAGE */,
    apply: (m) => m.fireRateMult = (m.fireRateMult || 1) * 0.85
  },
  {
    id: "gravity_mastery",
    name: "\u5F15\u529B\u7CBE\u901A",
    description: "\u6280\u80FD\u8303\u56F4 +20%",
    rarity: "COMMON",
    icon: "globe",
    classSpecific: "MAGE" /* MAGE */,
    apply: (m) => m.rangeMult = (m.rangeMult || 1) + 0.2
  },
  // Rare - New Mechanics
  {
    id: "void_armor",
    name: "\u865A\u7A7A\u62A4\u7532",
    description: "\u53D7\u5230\u4F24\u5BB3\u65F6 20% \u51E0\u7387\u514D\u75AB (\u95EA\u907F)",
    rarity: "RARE",
    icon: "shield",
    classSpecific: "MAGE" /* MAGE */,
    apply: (m) => m.blockChance = (m.blockChance || 0) + 0.2
  },
  {
    id: "paper_clone",
    name: "\u7EB8\u4EBA\u66FF\u8EAB",
    description: "\u95EA\u907F\u7387 +15%\uFF0C\u95EA\u907F\u65F6\u5728\u539F\u5730\u7559\u4E0B\u4E00\u4E2A\u5632\u8BBD\u654C\u4EBA\u7684\u7EB8\u4EBA\u3002",
    rarity: "RARE",
    icon: "user",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    apply: (m) => {
      m.blockChance = (m.blockChance || 0) + 0.15;
      m.paperDoll = true;
    }
  },
  // Epic - Playstyle Altering
  {
    id: "mantra_chanting",
    name: "\u771F\u8A00\u548F\u5531",
    description: "\u9759\u6B62\u4E0D\u52A8\u65F6\uFF0C\u6BCF\u79D2\u63D0\u5347 10% \u4F24\u5BB3\u4E0E\u8303\u56F4 (\u6700\u9AD8 50%)\uFF0C\u79FB\u52A8\u540E\u91CD\u7F6E\u3002",
    rarity: "EPIC",
    icon: "mic",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    apply: (m) => m.hasMantraChanting = true
  },
  {
    id: "five_elements",
    name: "\u4E94\u884C\u6D41\u8F6C",
    description: "\u83B7\u5F97\u5468\u671F\u6027\u5143\u7D20Buff (\u91D1\u6728\u6C34\u706B\u571F)\uFF0C\u6BCF 5 \u79D2\u5207\u6362\u4E00\u6B21\uFF0C\u63D0\u4F9B\u4E0D\u540C\u589E\u76CA\u3002",
    rarity: "EPIC",
    icon: "star",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    apply: (m) => m.hasFiveElements = true
  },
  {
    id: "void_walker",
    name: "\u865A\u7A7A\u884C\u8005",
    description: "\u51B2\u523A\u53D8\u4E3A\u77ED\u8DDD\u79BB\u77AC\u79FB\uFF0C\u5E76\u5728\u8D77\u70B9\u7559\u4E0B\u4E00\u4E2A\u5C0F\u578B\u9ED1\u6D1E\u7275\u5F15\u654C\u4EBA\u3002",
    rarity: "EPIC",
    icon: "wind",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    apply: (m) => {
    }
  }
];
var MAGE_EVOLUTIONS = [
  // S1 Evolutions (定魂咒) - skillSlot: 0
  {
    id: "nine_seal",
    name: "\u4E34\u5175\u6597\u8005\xB7\u96F7\u7F5A",
    description: "\u3010\u6280\u80FD1\u8FDB\u5316\u3011\u5B9A\u9B42\u5492\u53E0\u6EE19\u5C42\u89E6\u53D1\u3010\u4E5D\u5B57\u771F\u8A00\u3011\uFF0C\u4ECE\u5929\u9645\u5288\u4E0B\u91D1\u8272\u5929\u96F7\uFF0C\u9020\u6210\u5DE8\u989D\u8303\u56F4\u4F24\u5BB3\u5E76\u7729\u66551\u79D2\u3002",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 0,
    apply: (m) => m.hasSealingArray = true
  },
  {
    id: "talisman_storm",
    name: "\u7B26\u5492\u98CE\u66B4",
    description: "\u3010\u6280\u80FD1\u8FDB\u5316\u3011\u5B9A\u9B42\u5492\u5F15\u7206\u65F6\uFF0C\u6BCF\u4E2A\u6807\u8BB0\u5411\u5468\u56F4\u6700\u8FD13\u4E2A\u654C\u4EBA\u91CA\u653E\u8FDE\u9501\u95EA\u7535\uFF0C\u9020\u621050%\u4F24\u5BB3\u3002",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 0,
    apply: (m) => m.hasTalismanStorm = true
  },
  // S2 Evolutions (神罗天征) - skillSlot: 1
  {
    id: "celestial_repel",
    name: "\u795E\u7F57\u5929\u5F81\xB7\u9006",
    description: "\u3010\u6280\u80FD2\u8FDB\u5316\u3011\u795E\u7F57\u5929\u5F81\u91CA\u653E\u65A5\u529B\u6CE2\u65F6\uFF0C\u5C06\u654C\u4EBA\u5F39\u5E55**\u53CD\u5F39**\u4E3A\u8FFD\u8E2A\u7D2B\u8272\u98DE\u5251\u3002",
    rarity: "LEGENDARY",
    icon: "shield",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 1,
    apply: (m) => m.hasVoidReflection = true
  },
  {
    id: "gravity_crush",
    name: "\u4E07\u6709\u5F15\u529B\xB7\u788E",
    description: "\u3010\u6280\u80FD2\u8FDB\u5316\u3011\u795E\u7F57\u5929\u5F81\u4E2D\u5FC3\u70B9\u4EA7\u751F\u538B\u7F29\u529B\u573A\uFF0C\u654C\u4EBA\u88AB\u6301\u7EED\u5438\u5411\u4E2D\u5FC3\u5E76\u53D7\u5230\u6324\u538B\u4F24\u5BB3\u3002",
    rarity: "LEGENDARY",
    icon: "magnet",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 1,
    apply: (m) => m.hasGravityCrush = true
  },
  // S3 Evolutions (星落虚空印) - skillSlot: 2
  {
    id: "void_gate",
    name: "\u865A\u7A7A\u4E4B\u95E8",
    description: "\u3010\u6280\u80FD3\u8FDB\u5316\u3011\u661F\u843D\u865A\u7A7A\u5370\u6F14\u5316\u4E3A\u4F20\u9001\u95E8\uFF0C\u6301\u7EED\u4ECE\u4E2D\u53EC\u5524\u81EA\u52A8\u7D22\u654C\u7684\u7D2B\u8272\u7075\u5251\u3002",
    rarity: "LEGENDARY",
    icon: "magnet",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 2,
    apply: (m) => m.hasVoidGate = true
  },
  {
    id: "dimension_rift",
    name: "\u6B21\u5143\u88C2\u9699",
    description: "\u3010\u6280\u80FD3\u8FDB\u5316\u3011\u6309\u4E0B\u6280\u80FD\u952E\u53EF\u77AC\u79FB\u81F3\u865A\u7A7A\u5370\u4F4D\u7F6E\uFF0C\u5E76\u5728\u4E24\u70B9\u4E4B\u95F4\u5F62\u6210\u5207\u5272\u4E00\u5207\u7684\u7A7A\u95F4\u88C2\u7F1D\u3002",
    rarity: "LEGENDARY",
    icon: "wind",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 2,
    apply: (m) => m.hasDimensionRift = true
  },
  // S4 Evolutions (地爆天星) - skillSlot: 3
  {
    id: "taiji_domain",
    name: "\u592A\u6781\xB7\u4E24\u4EEA\u5FAE\u5C18\u9635",
    description: "\u3010\u6280\u80FD4\u8FDB\u5316\u3011\u4E07\u7B26\u671D\u5B97\u7ED3\u675F\u540E\u5728\u539F\u5730\u7ED3\u4E0B\u4E24\u4EEA\u5FAE\u5C18\u9635\uFF0C\u8303\u56F4\u5185\u654C\u4EBA\u51CF\u901F40%\u5E76\u6301\u7EED\u53D7\u4F24\uFF0C\u81EA\u8EAB\u83B7\u5F9715%\u8EB2\u907F\u7387\u3002",
    rarity: "LEGENDARY",
    icon: "globe",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 3,
    apply: (m) => m.hasTaijiDomain = true
  },
  {
    id: "tiangang_array",
    name: "\u795E\u96F7\xB7\u5929\u7F61\u9635",
    description: "\u3010\u6280\u80FD4\u8FDB\u5316\u3011\u4E07\u7B26\u671D\u5B97\u7ED3\u675F\u540E\uFF0C\u6301\u7EED3\u79D2\u53EC\u5524\u5929\u7F61\u795E\u96F7\u4E0E\u7075\u89C6\u98DE\u5251\u8F70\u51FB\u539F\u7206\u70B9\uFF0C\u88AB\u51FB\u4E2D\u7684\u654C\u4EBA\u9644\u52A020%\u8106\u5F31\u3002",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 3,
    apply: (m) => m.hasTiangangArray = true
  },
  // Passive Evolutions (被动) - skillSlot: 4
  {
    id: "soul_harvest",
    name: "\u7075\u9B42\u6536\u5272",
    description: "\u3010\u88AB\u52A8\u8FDB\u5316\u3011\u51FB\u6740\u654C\u4EBA\u65F6\u5438\u6536\u5176\u7075\u9B42\uFF0C\u6BCF10\u4E2A\u7075\u9B42\u6C38\u4E45\u63D0\u53471%\u4F24\u5BB3(\u6700\u9AD850%)\u3002\u7075\u9B42\u73AF\u7ED5\u73A9\u5BB6\u5F62\u6210\u62A4\u76FE\u3002",
    rarity: "LEGENDARY",
    icon: "skull",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 4,
    apply: (m) => m.hasSoulHarvest = true
  },
  {
    id: "chaos_barrier",
    name: "\u6DF7\u6C8C\u62A4\u76FE",
    description: "\u3010\u88AB\u52A8\u8FDB\u5316\u3011\u53D7\u5230\u81F4\u547D\u4F24\u5BB3\u65F6\u89E6\u53D1\u6DF7\u6C8C\u62A4\u76FE\uFF0C\u514D\u75AB2\u79D2\u5E76\u5BF9\u5468\u56F4\u654C\u4EBA\u9020\u6210\u53CD\u4F24\u3002\u51B7\u537460\u79D2\u3002",
    rarity: "LEGENDARY",
    icon: "shield",
    classSpecific: "MAGE" /* MAGE */,
    maxStacks: 1,
    skillSlot: 4,
    apply: (m) => m.hasChaosBarrier = true
  }
];

// configs/upgrades/gunner.ts
var GUNNER_UPGRADES = [
  {
    id: "rate_boost",
    name: "\u6781\u901F\u6273\u673A",
    description: "\u5C04\u901F +15%",
    rarity: "COMMON",
    icon: "zap",
    classSpecific: "GUNNER" /* GUNNER */,
    apply: (m) => m.fireRateMult *= 0.85
  },
  {
    id: "range_boost",
    name: "\u667A\u80FD\u7784\u51C6\u955C",
    description: "\u5C04\u7A0B +25%",
    rarity: "COMMON",
    icon: "crosshair",
    classSpecific: "GUNNER" /* GUNNER */,
    apply: (m) => m.rangeMult += 0.25
  },
  {
    id: "multi_shot",
    name: "\u5206\u88C2\u819B\u5BA4",
    description: "\u6295\u5C04\u7269 +1, \u4F24\u5BB3 -15%",
    rarity: "EPIC",
    icon: "copy",
    classSpecific: "GUNNER" /* GUNNER */,
    apply: (m) => {
      m.extraProjectiles += 1;
      m.damageMult *= 0.85;
    }
  },
  {
    id: "sniper",
    name: "\u78C1\u8F68\u70AE\u6A21\u7EC4",
    description: "\u4F24\u5BB3 +50%, \u5C04\u901F -20%",
    rarity: "EPIC",
    icon: "target",
    classSpecific: "GUNNER" /* GUNNER */,
    apply: (m) => {
      m.damageMult += 0.5;
      m.fireRateMult *= 1.2;
    }
  },
  {
    id: "depleted_uranium",
    name: "\u8D2B\u94C0\u7A7F\u7532\u5F39",
    description: "\u4F24\u5BB3 +40%, \u51FB\u9000\u5927\u5E45\u63D0\u5347",
    rarity: "EPIC",
    icon: "bomb",
    classSpecific: "GUNNER" /* GUNNER */,
    apply: (m) => {
      m.damageMult += 0.4;
      m.knockbackMult = (m.knockbackMult || 1) + 1.5;
    }
  },
  // Legendary: Funnel System
  {
    id: "funnel_system",
    name: "\u6D6E\u6E38\u70AE\u9635\u5217",
    description: "\u589E\u52A0 1 \u4E2A\u60AC\u6D6E\u50DA\u673A (\u81EA\u52A8\u7D22\u654C)",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "GUNNER" /* GUNNER */,
    maxStacks: 5,
    apply: (m) => m.funnelCount = (m.funnelCount || 0) + 1
  },
  // Funnel Upgrades (Require Funnel System)
  {
    id: "funnel_overclock",
    name: "\u667A\u68B0\u8D85\u9891",
    description: "\u6D6E\u6E38\u70AE\u653B\u901F +50%",
    rarity: "RARE",
    icon: "wind",
    classSpecific: "GUNNER" /* GUNNER */,
    prerequisite: "funnel_system",
    apply: (m) => m.funnelFireRateMult = (m.funnelFireRateMult || 1) * 1.5
  },
  {
    id: "funnel_tesla",
    name: "\u7279\u65AF\u62C9\u7EBF\u5708",
    description: "\u6D6E\u6E38\u70AE\u9644\u5E26 30% \u9EBB\u75F9\u51E0\u7387",
    rarity: "EPIC",
    icon: "zap",
    classSpecific: "GUNNER" /* GUNNER */,
    prerequisite: "funnel_system",
    maxStacks: 3,
    apply: (m) => m.funnelElectricChance = (m.funnelElectricChance || 0) + 0.3
  },
  {
    id: "funnel_napalm",
    name: "\u767D\u78F7\u5F39\u5934",
    description: "\u6D6E\u6E38\u70AE\u9644\u5E26 30% \u707C\u70E7\u51E0\u7387",
    rarity: "EPIC",
    icon: "flame",
    classSpecific: "GUNNER" /* GUNNER */,
    prerequisite: "funnel_system",
    maxStacks: 3,
    apply: (m) => m.funnelBurnChance = (m.funnelBurnChance || 0) + 0.3
  }
];
var GUNNER_EVOLUTIONS = [
  {
    id: "explosive_rounds",
    name: "\u4EA1\u547D\u5F92\u534F\u8BAE",
    description: "\u3010\u4E13\u5C5E\u3011\u666E\u901A\u5C04\u51FB\u6709\u51E0\u7387\u89E6\u53D1\u7206\u70B8(AoE)\u3002\u5B50\u5F39\u547D\u4E2D\u654C\u4EBA\u540E\u4EA7\u751F\u5C0F\u8303\u56F4\u7206\u7834\u3002",
    rarity: "LEGENDARY",
    icon: "bomb",
    classSpecific: "GUNNER" /* GUNNER */,
    maxStacks: 1,
    apply: (m) => m.explosiveShots = true
  },
  {
    id: "inferno_fan",
    name: "\u5730\u72F1\u67AA\u7BA1",
    description: "\u3010\u4E13\u5C5E\u3011\u4EA1\u547D\u8FDE\u5C04\u53D8\u4E3A100\u53D1\u7A7F\u900F\u5F39\u5E55\uFF0C\u6A21\u62DF14\u53D1\u5F39\u5939\u4F24\u5BB3\u5FAA\u73AF(\u542B\u66B4\u51FB)\uFF0C\u9644\u5E26\u52A8\u6001\u706B\u5149\u3002",
    rarity: "LEGENDARY",
    icon: "flame",
    classSpecific: "GUNNER" /* GUNNER */,
    maxStacks: 1,
    apply: (m) => m.fanFire = true
  },
  {
    id: "tesla_lasso",
    name: "\u96F7\u9706\u8B66\u957F",
    description: "\u3010\u4E13\u5C5E\u3011\u7535\u78C1\u5957\u7D22\u6301\u7EED\u653E\u7535\uFF0C\u7ED3\u675F\u65F6\u5F15\u7206\u7535\u78C1\u573A\u9020\u6210180%\u8303\u56F4\u4F24\u5BB3 (\u767D\u9EC4\u7D2B\u7279\u6548)\u3002",
    rarity: "LEGENDARY",
    icon: "zap",
    classSpecific: "GUNNER" /* GUNNER */,
    maxStacks: 1,
    apply: (m) => m.lassoShock = true
  },
  {
    id: "quick_draw_prep",
    name: "\u901F\u5C04\u51C6\u5907",
    description: "\u3010\u4E13\u5C5E\u3011\u51B2\u523A\u540E\u7ACB\u5373\u586B\u88C5 3 \u53D1\u6781\u901F\u5C04\u51FB\u5B50\u5F39\uFF0C\u4E14 3 \u79D2\u5185\u6362\u5F39\u65F6\u95F4\u51CF\u534A\u3002",
    rarity: "LEGENDARY",
    icon: "wind",
    classSpecific: "GUNNER" /* GUNNER */,
    maxStacks: 1,
    apply: (m) => {
    }
    // Logic handled in GameCanvas
  }
];

// configs/upgrades/index.ts
var ALL_UPGRADES = [
  ...SHARED_UPGRADES,
  ...GUNNER_UPGRADES,
  ...SAMURAI_UPGRADES,
  ...MAGE_UPGRADES
];
var ALL_EVOLUTIONS = [
  ...GUNNER_EVOLUTIONS,
  ...SAMURAI_EVOLUTIONS,
  ...MAGE_EVOLUTIONS
];

// configs/palettes/maps.ts
var MAP_PALETTES = {
  ["GRASSLAND" /* GRASSLAND */]: {
    ["SUNNY" /* SUNNY */]: {
      BG: "#3b82f6",
      GRASS_VARIANTS: ["#4d7c0f", "#528014", "#47730e", "#568418", "#4f7d11"],
      GRASS: "#718f5a",
      GRASS_BASE: "#718f5a",
      GRASS_LIGHT: "#91a86d",
      GRASS_SHADOW: "#536f48",
      GRASS_DARK: "#536f48",
      DIRT: "#a77f57",
      DIRT_LIGHT: "#c49a6c",
      DIRT_SPEC: "#725c49",
      PEBBLE: "#7d7a6d",
      LEAF_VARIANTS: ["#d97706", "#b45309", "#65a30d", "#a16207", "#84cc16"],
      FLOWER_VARIANTS: ["#fef08a", "#fecaca", "#e9d5ff", "#fed7aa"],
      WATER: "#0ea5e9",
      WATER_LIGHT: "#7dd3fc",
      WATER_DEEP: "#0369a1",
      WATER_SHORE: "#7dd3fc",
      WATER_FOAM: "rgba(255,255,255,0.3)",
      MOUNTAIN: "#475569",
      MOUNTAIN_SHADOW: "#334155",
      MOUNTAIN_LIGHT: "#64748b",
      MOUNTAIN_HIGHLIGHT: "#f1f5f9",
      MOUNTAIN_SIDE: "#475569",
      MOUNTAIN_TOP: "#64748b",
      TREE_DARK: "#38594a",
      TREE_LIGHT: "#6f8f62",
      TREE_TRUNK: "#70563f",
      TINT: "rgba(255, 244, 214, 0.06)"
    },
    ["RAIN" /* RAIN */]: {
      BG: "#1e293b",
      GRASS_VARIANTS: ["#3f6212", "#3a5a11", "#426813"],
      GRASS: "#3f6212",
      GRASS_LIGHT: "#4d7c0f",
      GRASS_SHADOW: "#020617",
      DIRT: "#78350f",
      DIRT_LIGHT: "#92400e",
      DIRT_SPEC: "#1e293b",
      PEBBLE: "#475569",
      LEAF_VARIANTS: ["#3f6212", "#14532d"],
      FLOWER_VARIANTS: ["#93c5fd"],
      WATER: "#1d4ed8",
      WATER_LIGHT: "#3b82f6",
      WATER_DEEP: "#1e3a8a",
      WATER_SHORE: "#3b82f6",
      WATER_FOAM: "rgba(255,255,255,0.2)",
      MOUNTAIN: "#1e293b",
      MOUNTAIN_SHADOW: "#0f172a",
      MOUNTAIN_LIGHT: "#334155",
      MOUNTAIN_HIGHLIGHT: "#94a3b8",
      MOUNTAIN_SIDE: "#1e293b",
      MOUNTAIN_TOP: "#334155",
      TREE_DARK: "#0f172a",
      TREE_LIGHT: "#3f6212",
      TREE_TRUNK: "#14532d",
      TINT: "rgba(10, 20, 40, 0.3)"
    },
    ["NEON_NIGHT" /* NEON_NIGHT */]: {
      BG: "#020617",
      GRASS_VARIANTS: ["#0f172a", "#11192e", "#0d1526"],
      GRASS: "#0f172a",
      GRASS_LIGHT: "#1e293b",
      GRASS_SHADOW: "#000000",
      DIRT: "#334155",
      DIRT_LIGHT: "#475569",
      DIRT_SPEC: "#000",
      PEBBLE: "#1e293b",
      LEAF_VARIANTS: ["#1e1b4b", "#312e81"],
      FLOWER_VARIANTS: ["#4c1d95"],
      WATER: "#312e81",
      WATER_LIGHT: "#4338ca",
      WATER_DEEP: "#1e1b4b",
      WATER_SHORE: "#4338ca",
      WATER_FOAM: "rgba(129, 140, 248, 0.1)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#374151",
      MOUNTAIN_SIDE: "#020617",
      MOUNTAIN_TOP: "#1e1b4b",
      TREE_DARK: "#000000",
      TREE_LIGHT: "#172554",
      TREE_TRUNK: "#020617",
      TINT: "rgba(0, 0, 0, 0.5)"
    },
    ["BLOOD_MOON" /* BLOOD_MOON */]: {
      BG: "#2a0a0a",
      GRASS_VARIANTS: ["#450a0a", "#5c1010", "#3b0606"],
      GRASS: "#450a0a",
      GRASS_LIGHT: "#7f1d1d",
      GRASS_SHADOW: "#000000",
      DIRT: "#450a0a",
      DIRT_LIGHT: "#7f1d1d",
      DIRT_SPEC: "#991b1b",
      PEBBLE: "#222",
      LEAF_VARIANTS: ["#991b1b", "#ef4444"],
      FLOWER_VARIANTS: ["#ef4444"],
      WATER: "#7f1d1d",
      WATER_LIGHT: "#ef4444",
      WATER_DEEP: "#2a0a0a",
      WATER_SHORE: "#ef4444",
      WATER_FOAM: "rgba(239, 68, 68, 0.2)",
      MOUNTAIN: "#2a0a0a",
      MOUNTAIN_SHADOW: "#000",
      MOUNTAIN_LIGHT: "#450a0a",
      MOUNTAIN_HIGHLIGHT: "#ef4444",
      MOUNTAIN_SIDE: "#2a0a0a",
      MOUNTAIN_TOP: "#450a0a",
      TREE_DARK: "#000",
      TREE_LIGHT: "#7f1d1d",
      TREE_TRUNK: "#2a0a0a",
      TINT: "rgba(100, 0, 0, 0.3)"
    },
    ["FOG" /* FOG */]: {
      BG: "#94a3b8",
      GRASS_VARIANTS: ["#4d7c0f", "#528014", "#47730e"],
      GRASS: "#4d7c0f",
      GRASS_LIGHT: "#65a30d",
      GRASS_SHADOW: "#365314",
      GRASS_BASE: "#4d7c0f",
      GRASS_DARK: "#365314",
      DIRT: "#78350f",
      DIRT_LIGHT: "#92400e",
      DIRT_SPEC: "#57534e",
      PEBBLE: "#78716c",
      LEAF_VARIANTS: ["#92400e", "#a16207"],
      FLOWER_VARIANTS: ["#fef9c3", "#fecaca"],
      WATER: "#0ea5e9",
      WATER_LIGHT: "#7dd3fc",
      WATER_DEEP: "#0369a1",
      WATER_SHORE: "#7dd3fc",
      WATER_FOAM: "rgba(255,255,255,0.2)",
      MOUNTAIN: "#475569",
      MOUNTAIN_SHADOW: "#334155",
      MOUNTAIN_LIGHT: "#64748b",
      MOUNTAIN_HIGHLIGHT: "#cbd5e1",
      MOUNTAIN_SIDE: "#475569",
      MOUNTAIN_TOP: "#64748b",
      TREE_DARK: "#1e293b",
      TREE_LIGHT: "#65a30d",
      TREE_TRUNK: "#365314",
      TINT: "rgba(148, 163, 184, 0.15)"
    }
  },
  ["ICE_WORLD" /* ICE_WORLD */]: {
    ["SUNNY" /* SUNNY */]: {
      BG: "#f0f9ff",
      GRASS_VARIANTS: ["#cbd5e1", "#d1d9e6", "#c4cbd9"],
      GRASS: "#cbd5e1",
      GRASS_SHADOW: "#94a3b8",
      GRASS_LIGHT: "#f1f5f9",
      DIRT: "#64748b",
      DIRT_LIGHT: "#94a3b8",
      DIRT_SPEC: "#475569",
      PEBBLE: "#334155",
      LEAF_VARIANTS: ["#94a3b8"],
      FLOWER_VARIANTS: ["#e0f2fe"],
      WATER: "#bae6fd",
      WATER_SHORE: "#e0f2fe",
      WATER_DEEP: "#7dd3fc",
      WATER_LIGHT: "#e0f2fe",
      WATER_FOAM: "rgba(255,255,255,0.5)",
      MOUNTAIN: "#475569",
      MOUNTAIN_SHADOW: "#334155",
      MOUNTAIN_LIGHT: "#64748b",
      MOUNTAIN_HIGHLIGHT: "#ffffff",
      MOUNTAIN_SIDE: "#475569",
      MOUNTAIN_TOP: "#f8fafc",
      TREE_DARK: "#1e293b",
      TREE_LIGHT: "#cbd5e1",
      TREE_TRUNK: "#475569",
      TINT: "rgba(255, 255, 255, 0.0)"
    },
    ["RAIN" /* RAIN */]: {
      BG: "#e2e8f0",
      GRASS_VARIANTS: ["#94a3b8", "#99aabf", "#8f9db0"],
      GRASS: "#94a3b8",
      GRASS_SHADOW: "#64748b",
      GRASS_LIGHT: "#cbd5e1",
      DIRT_SPEC: "#334155",
      PEBBLE: "#1e293b",
      DIRT: "#475569",
      DIRT_LIGHT: "#64748b",
      LEAF_VARIANTS: ["#64748b"],
      FLOWER_VARIANTS: ["#bae6fd"],
      WATER: "#7dd3fc",
      WATER_SHORE: "#bae6fd",
      WATER_DEEP: "#38bdf8",
      WATER_LIGHT: "#bae6fd",
      WATER_FOAM: "rgba(255,255,255,0.4)",
      MOUNTAIN: "#1e293b",
      MOUNTAIN_SHADOW: "#0f172a",
      MOUNTAIN_LIGHT: "#334155",
      MOUNTAIN_HIGHLIGHT: "#cbd5e1",
      MOUNTAIN_SIDE: "#1e293b",
      MOUNTAIN_TOP: "#334155",
      TREE_DARK: "#0f172a",
      TREE_LIGHT: "#94a3b8",
      TREE_TRUNK: "#1e293b",
      TINT: "rgba(200, 220, 255, 0.1)"
    },
    ["NEON_NIGHT" /* NEON_NIGHT */]: {
      BG: "#020617",
      GRASS_VARIANTS: ["#0f172a", "#11192e"],
      GRASS: "#0f172a",
      GRASS_SHADOW: "#020617",
      GRASS_LIGHT: "#1e293b",
      DIRT_SPEC: "#000",
      PEBBLE: "#000",
      DIRT: "#334155",
      DIRT_LIGHT: "#475569",
      LEAF_VARIANTS: ["#1e1b4b"],
      FLOWER_VARIANTS: ["#172554"],
      WATER: "#1d4ed8",
      WATER_SHORE: "#3b82f6",
      WATER_DEEP: "#172554",
      WATER_LIGHT: "#3b82f6",
      WATER_FOAM: "rgba(59, 130, 246, 0.2)",
      MOUNTAIN: "#020617",
      MOUNTAIN_SHADOW: "#000",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#374151",
      MOUNTAIN_SIDE: "#020617",
      MOUNTAIN_TOP: "#1e3a8a",
      TREE_DARK: "#000000",
      TREE_LIGHT: "#1e3a8a",
      TREE_TRUNK: "#020617",
      TINT: "rgba(2, 6, 23, 0.4)"
    },
    ["BLOOD_MOON" /* BLOOD_MOON */]: {
      BG: "#2a0a0a",
      GRASS_VARIANTS: ["#450a0a", "#5c1010"],
      GRASS: "#450a0a",
      GRASS_SHADOW: "#1a0505",
      GRASS_LIGHT: "#5c1010",
      DIRT_SPEC: "#000",
      PEBBLE: "#000",
      DIRT: "#2a0a0a",
      DIRT_LIGHT: "#450a0a",
      LEAF_VARIANTS: ["#7f1d1d"],
      FLOWER_VARIANTS: ["#ef4444"],
      WATER: "#450a0a",
      WATER_SHORE: "#7f1d1d",
      WATER_DEEP: "#2a0a0a",
      WATER_LIGHT: "#7f1d1d",
      WATER_FOAM: "rgba(239, 68, 68, 0.4)",
      MOUNTAIN: "#1a0505",
      MOUNTAIN_SHADOW: "#000",
      MOUNTAIN_LIGHT: "#450a0a",
      MOUNTAIN_HIGHLIGHT: "#ef4444",
      MOUNTAIN_SIDE: "#1a0505",
      MOUNTAIN_TOP: "#450a0a",
      TREE_DARK: "#000",
      TREE_LIGHT: "#7f1d1d",
      TREE_TRUNK: "#1a0505",
      TINT: "rgba(100, 0, 0, 0.3)"
    },
    ["FOG" /* FOG */]: {
      BG: "#cbd5e1",
      GRASS_VARIANTS: ["#cbd5e1", "#d1d9e6"],
      GRASS: "#cbd5e1",
      GRASS_SHADOW: "#94a3b8",
      GRASS_LIGHT: "#f1f5f9",
      DIRT: "#64748b",
      DIRT_LIGHT: "#94a3b8",
      DIRT_SPEC: "#475569",
      PEBBLE: "#334155",
      LEAF_VARIANTS: ["#94a3b8"],
      FLOWER_VARIANTS: ["#e0f2fe"],
      WATER: "#bae6fd",
      WATER_SHORE: "#e0f2fe",
      WATER_DEEP: "#7dd3fc",
      WATER_LIGHT: "#e0f2fe",
      WATER_FOAM: "rgba(255,255,255,0.3)",
      MOUNTAIN: "#475569",
      MOUNTAIN_SHADOW: "#334155",
      MOUNTAIN_LIGHT: "#64748b",
      MOUNTAIN_HIGHLIGHT: "#ffffff",
      MOUNTAIN_SIDE: "#475569",
      MOUNTAIN_TOP: "#f8fafc",
      TREE_DARK: "#1e293b",
      TREE_LIGHT: "#cbd5e1",
      TREE_TRUNK: "#475569",
      TINT: "rgba(203, 213, 225, 0.2)"
    }
  },
  ["DRAGON_PLATFORM" /* DRAGON_PLATFORM */]: {
    ["SUNNY" /* SUNNY */]: {
      BG: "#e0f2fe",
      GRASS_VARIANTS: ["#e0f2fe", "#f0f9ff"],
      GRASS: "#e0f2fe",
      GRASS_LIGHT: "#f0f9ff",
      GRASS_SHADOW: "#bae6fd",
      DIRT: "#94a3b8",
      DIRT_LIGHT: "#cbd5e1",
      DIRT_SPEC: "#64748b",
      PEBBLE: "#475569",
      LEAF_VARIANTS: ["#7dd3fc"],
      FLOWER_VARIANTS: ["#a5f3fc"],
      WATER: "#38bdf8",
      WATER_LIGHT: "#7dd3fc",
      WATER_DEEP: "#0284c7",
      WATER_SHORE: "#bae6fd",
      WATER_FOAM: "rgba(255,255,255,0.5)",
      MOUNTAIN: "#64748b",
      MOUNTAIN_SHADOW: "#475569",
      MOUNTAIN_LIGHT: "#94a3b8",
      MOUNTAIN_HIGHLIGHT: "#f1f5f9",
      MOUNTAIN_SIDE: "#64748b",
      MOUNTAIN_TOP: "#e2e8f0",
      TREE_DARK: "#334155",
      TREE_LIGHT: "#7dd3fc",
      TREE_TRUNK: "#475569",
      TINT: "rgba(186, 230, 253, 0.1)"
    },
    ["RAIN" /* RAIN */]: {
      BG: "#e0f2fe",
      GRASS_VARIANTS: ["#bae6fd"],
      GRASS: "#bae6fd",
      GRASS_LIGHT: "#e0f2fe",
      GRASS_SHADOW: "#7dd3fc",
      DIRT: "#64748b",
      DIRT_LIGHT: "#94a3b8",
      DIRT_SPEC: "#475569",
      PEBBLE: "#334155",
      LEAF_VARIANTS: ["#7dd3fc"],
      FLOWER_VARIANTS: ["#38bdf8"],
      WATER: "#0284c7",
      WATER_LIGHT: "#38bdf8",
      WATER_DEEP: "#0369a1",
      WATER_SHORE: "#7dd3fc",
      WATER_FOAM: "rgba(255,255,255,0.3)",
      MOUNTAIN: "#475569",
      MOUNTAIN_SHADOW: "#334155",
      MOUNTAIN_LIGHT: "#64748b",
      MOUNTAIN_HIGHLIGHT: "#cbd5e1",
      MOUNTAIN_SIDE: "#475569",
      MOUNTAIN_TOP: "#94a3b8",
      TREE_DARK: "#1e293b",
      TREE_LIGHT: "#38bdf8",
      TREE_TRUNK: "#334155",
      TINT: "rgba(186, 230, 253, 0.2)"
    },
    ["NEON_NIGHT" /* NEON_NIGHT */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.15)"
    },
    ["BLOOD_MOON" /* BLOOD_MOON */]: {
      BG: "#e0f2fe",
      GRASS_VARIANTS: ["#e0f2fe"],
      GRASS: "#e0f2fe",
      GRASS_LIGHT: "#f0f9ff",
      GRASS_SHADOW: "#bae6fd",
      DIRT: "#94a3b8",
      DIRT_LIGHT: "#cbd5e1",
      DIRT_SPEC: "#64748b",
      PEBBLE: "#475569",
      LEAF_VARIANTS: ["#7dd3fc"],
      FLOWER_VARIANTS: ["#a5f3fc"],
      WATER: "#38bdf8",
      WATER_LIGHT: "#7dd3fc",
      WATER_DEEP: "#0284c7",
      WATER_SHORE: "#bae6fd",
      WATER_FOAM: "rgba(255,255,255,0.5)",
      MOUNTAIN: "#64748b",
      MOUNTAIN_SHADOW: "#475569",
      MOUNTAIN_LIGHT: "#94a3b8",
      MOUNTAIN_HIGHLIGHT: "#f1f5f9",
      MOUNTAIN_SIDE: "#64748b",
      MOUNTAIN_TOP: "#e2e8f0",
      TREE_DARK: "#334155",
      TREE_LIGHT: "#7dd3fc",
      TREE_TRUNK: "#475569",
      TINT: "rgba(186, 230, 253, 0.1)"
    },
    ["FOG" /* FOG */]: {
      BG: "#f0f9ff",
      GRASS_VARIANTS: ["#e0f2fe"],
      GRASS: "#e0f2fe",
      GRASS_LIGHT: "#f0f9ff",
      GRASS_SHADOW: "#bae6fd",
      DIRT: "#cbd5e1",
      DIRT_LIGHT: "#e2e8f0",
      DIRT_SPEC: "#94a3b8",
      PEBBLE: "#64748b",
      LEAF_VARIANTS: ["#bae6fd"],
      FLOWER_VARIANTS: ["#e0f2fe"],
      WATER: "#7dd3fc",
      WATER_LIGHT: "#bae6fd",
      WATER_DEEP: "#38bdf8",
      WATER_SHORE: "#e0f2fe",
      WATER_FOAM: "rgba(255,255,255,0.6)",
      MOUNTAIN: "#94a3b8",
      MOUNTAIN_SHADOW: "#64748b",
      MOUNTAIN_LIGHT: "#cbd5e1",
      MOUNTAIN_HIGHLIGHT: "#ffffff",
      MOUNTAIN_SIDE: "#94a3b8",
      MOUNTAIN_TOP: "#f8fafc",
      TREE_DARK: "#475569",
      TREE_LIGHT: "#bae6fd",
      TREE_TRUNK: "#64748b",
      TINT: "rgba(240, 249, 255, 0.3)"
    }
  },
  ["TRAINING_GRID" /* TRAINING_GRID */]: {
    ["SUNNY" /* SUNNY */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.05)"
    },
    ["RAIN" /* RAIN */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.05)"
    },
    ["NEON_NIGHT" /* NEON_NIGHT */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.05)"
    },
    ["BLOOD_MOON" /* BLOOD_MOON */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.05)"
    },
    ["FOG" /* FOG */]: {
      BG: "#0f172a",
      GRASS_VARIANTS: ["#1e293b"],
      GRASS: "#1e293b",
      GRASS_LIGHT: "#334155",
      GRASS_SHADOW: "#0f172a",
      DIRT: "#1e293b",
      DIRT_LIGHT: "#334155",
      DIRT_SPEC: "#0f172a",
      PEBBLE: "#020617",
      LEAF_VARIANTS: ["#22d3ee"],
      FLOWER_VARIANTS: ["#06b6d4"],
      WATER: "#0891b2",
      WATER_LIGHT: "#22d3ee",
      WATER_DEEP: "#0e7490",
      WATER_SHORE: "#67e8f9",
      WATER_FOAM: "rgba(34, 211, 238, 0.3)",
      MOUNTAIN: "#0f172a",
      MOUNTAIN_SHADOW: "#020617",
      MOUNTAIN_LIGHT: "#1e293b",
      MOUNTAIN_HIGHLIGHT: "#06b6d4",
      MOUNTAIN_SIDE: "#0f172a",
      MOUNTAIN_TOP: "#22d3ee",
      TREE_DARK: "#020617",
      TREE_LIGHT: "#22d3ee",
      TREE_TRUNK: "#0f172a",
      TINT: "rgba(6, 182, 212, 0.05)"
    }
  }
};

// configs/narratives/boss.ts
var BOSS_NARRATIVES = {
  ["TOXIC_TITAN" /* TOXIC_TITAN */]: {
    discovery: {
      ["SAMURAI" /* SAMURAI */]: {
        id: "disc_titan_sam",
        text: '"\u5927\u5730\u6DF1\u5904\u4F20\u6765\u7684\u5F8B\u52A8...\u8FD9\u80A1\u6076\u610F\u4EE4\u4EBA\u4F5C\u5455\u3002"',
        speakerName: "\u5251\u5B97",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#22d3ee"
      },
      ["GUNNER" /* GUNNER */]: {
        id: "disc_titan_gun",
        text: '"\u76D6\u683C\u8BA1\u6570\u5668\u7206\u8868\u4E86\uFF01\u8FD9\u5BB6\u4F19\u662F\u6709\u6BD2\u7684\u3002"',
        speakerName: "\u8D4F\u91D1\u730E\u4EBA",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#facc15"
      },
      ["MAGE" /* MAGE */]: {
        id: "disc_titan_mag",
        text: '"\u8150\u5316\u7684\u6839\u6E90\u5DF2\u82CF\u9192...\u5FC5\u987B\u5C06\u5176\u51C0\u5316\u3002"',
        speakerName: "\u672F\u58EB",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#a855f7"
      }
    },
    disturbance: [
      { id: "disturb_titan_1", text: '"\u8C01\u6562...\u6253\u6270...\u957F\u7720..."', speakerName: "\u5267\u6BD2\u6CF0\u5766", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#a855f7" },
      { id: "disturb_titan_2", text: '"\u8150\u5316...\u5C06\u541E\u566C...\u4E00\u5207..."', speakerName: "\u5267\u6BD2\u6CF0\u5766", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#a855f7" },
      { id: "disturb_titan_3", text: '"\u4F60\u4EEC...\u5C06\u6210\u4E3A...\u517B\u6599..."', speakerName: "\u5267\u6BD2\u6CF0\u5766", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#ef4444" }
    ],
    arrival: {
      id: "arrival_titan",
      text: '"\u611F\u53D7\u4E07\u53E4\u7684\u5267\u6BD2\u4E0E\u6124\u6012\u5427\uFF01\uFF01"',
      speakerName: "\u5267\u6BD2\u6CF0\u5766",
      speakerType: "BOSS",
      duration: 5e3,
      priority: 3,
      color: "#a855f7"
    }
  },
  ["SHOGUN" /* SHOGUN */]: {
    discovery: {
      ["SAMURAI" /* SAMURAI */]: {
        id: "disc_samurai",
        text: '"\u6B64\u5730\u5996\u6C14\u51B2\u5929...\u5251\u8EAB\u5728\u98A4\u6296\u3002"',
        speakerName: "\u5251\u5B97",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#22d3ee"
      },
      ["GUNNER" /* GUNNER */]: {
        id: "disc_gunner",
        text: '"\u4FA6\u6D4B\u5230\u5F02\u5E38\u751F\u7269\u8BFB\u6570\u3002\u8FD9\u53EF\u662F\u4E2A\u5927\u5355\u5B50\u3002"',
        speakerName: "\u8D4F\u91D1\u730E\u4EBA",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#facc15"
      },
      ["MAGE" /* MAGE */]: {
        id: "disc_mage",
        text: '"\u81EA\u7136\u80FD\u91CF\u5728...\u5C16\u53EB\uFF1F\u8FD9\u91CC\u4E0D\u5BF9\u52B2\u3002"',
        speakerName: "\u672F\u58EB",
        speakerType: "PLAYER",
        duration: 4e3,
        priority: 1,
        color: "#a855f7"
      }
    },
    disturbance: [
      { id: "disturb_1", text: '"\u79BB\u5F00...\u8FD9\u91CC..."', speakerName: "???", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#22c55e" },
      { id: "disturb_2", text: '"\u4F60...\u7ADF\u6562..."', speakerName: "???", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#22c55e" },
      { id: "disturb_3", text: '"\u8FD9\u662F\u4F60\u81EA\u627E\u7684\uFF01\uFF01"', speakerName: "???", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#ef4444" }
    ],
    arrival: {
      id: "arrival",
      text: '"\u611F\u53D7\u5927\u5730\u7684\u6124\u6012\u5427\uFF01\uFF01"',
      speakerName: "\u5267\u6BD2\u6CF0\u5766",
      speakerType: "BOSS",
      duration: 5e3,
      priority: 3,
      color: "#22c55e"
    }
  },
  ["CONSTRUCT" /* CONSTRUCT */]: {
    discovery: {
      ["SAMURAI" /* SAMURAI */]: { id: "disc_ice_sam", text: '"\u597D\u51B7\u7684\u6740\u6C14...\u770B\u6765\u6765\u8005\u4E0D\u5584\u3002"', speakerName: "\u5251\u5B97", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#22d3ee" },
      ["GUNNER" /* GUNNER */]: { id: "disc_ice_gun", text: '"\u7CFB\u7EDF\u8B66\u544A\uFF1A\u73AF\u5883\u6E29\u5EA6\u6025\u5267\u4E0B\u964D\u3002"', speakerName: "\u8D4F\u91D1\u730E\u4EBA", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#facc15" },
      ["MAGE" /* MAGE */]: { id: "disc_ice_mag", text: '"\u8FD9\u4E0D\u662F\u81EA\u7136\u5F62\u6210\u7684\u51B0\u96EA...\u662F\u9B54\u6CD5\u3002"', speakerName: "\u672F\u58EB", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#a855f7" }
    },
    disturbance: [
      { id: "disturb_ice_1", text: '"\u51BB\u7ED3..."', speakerName: "\u6781\u5BD2\u9886\u4E3B", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#bae6fd" }
    ],
    arrival: {
      id: "arrival_ice",
      text: '"\u6C38\u6052\u7684\u51AC\u65E5...\u964D\u4E34\u3002"',
      speakerName: "\u6781\u5BD2\u9886\u4E3B",
      speakerType: "BOSS",
      duration: 5e3,
      priority: 3,
      color: "#bae6fd"
    }
  },
  ["DEVIL_BOY" /* DEVIL_BOY */]: {
    discovery: {
      ["SAMURAI" /* SAMURAI */]: { id: "disc_db_sam", text: '"\u8FD9\u79CD\u7099\u70ED\u800C\u6D51\u6D4A\u7684\u6C14\u606F...\u8FD9\u5C31\u662F\u5730\u72F1\u7684\u6076\u7AE5\u5417\uFF1F"', speakerName: "\u5251\u5B97", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#22d3ee" },
      ["GUNNER" /* GUNNER */]: { id: "disc_db_gun", text: '"\u70ED\u80FD\u7279\u5F81\u4E0D\u7B26\u5408\u5E38\u7406...\u563F\uFF0C\u8FD9\u5C0F\u5BB6\u4F19\u770B\u8D77\u6765\u633A\u51F6\u7684\u3002"', speakerName: "\u8D4F\u91D1\u730E\u4EBA", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#facc15" },
      ["MAGE" /* MAGE */]: { id: "disc_db_mag", text: '"\u626D\u66F2\u7684\u865A\u7A7A\u4E0E\u90AA\u706B...\u5B83\u7684\u5B58\u5728\u672C\u8EAB\u5C31\u662F\u5BF9\u6CD5\u5219\u7684\u4EB5\u6E0E\u3002"', speakerName: "\u672F\u58EB", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#a855f7" }
    },
    disturbance: [
      { id: "disturb_db_1", text: '"\u563B\u563B...\u53C8\u6709\u65B0\u7684\u73A9\u5177\u4E86..."', speakerName: "\u6076\u9B54\u5C0F\u5B50", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#ef4444" },
      { id: "disturb_db_2", text: '"\u6211\u4F1A\u4E00\u70B9\u4E00\u70B9...\u628A\u4F60\u6495\u788E..."', speakerName: "\u6076\u9B54\u5C0F\u5B50", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#ef4444" }
    ],
    arrival: {
      id: "arrival_db",
      text: '"\u6B22\u8FCE\u6765\u5230\u5730\u72F1\uFF01\u6211\u4EEC\u8981\u73A9\u5F97\u5F00\u5FC3\u70B9\u54E6\uFF01"',
      speakerName: "\u6076\u9B54\u5C0F\u5B50",
      speakerType: "BOSS",
      duration: 5e3,
      priority: 3,
      color: "#ef4444"
    }
  },
  ["FROST_HETEROMORPH" /* FROST_HETEROMORPH */]: {
    discovery: {
      ["SAMURAI" /* SAMURAI */]: { id: "disc_fh_sam", text: '"\u524D\u65B9\u662F\u4E00\u80A1\u626D\u66F2\u7684\u6781\u5BD2\uFF0C\u4E0D\u4F3C\u5BFB\u5E38\u51B0\u96EA\u3002"', speakerName: "\u5251\u5B97", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#22d3ee" },
      ["GUNNER" /* GUNNER */]: { id: "disc_fh_gun", text: '"\u8B66\u544A\uFF1A\u51B7\u5374\u6DB2\u6709\u51BB\u7ED3\u5371\u9669\uFF0C\u5468\u56F4\u8BFB\u6570\u5F02\u5E38\u3002"', speakerName: "\u8D4F\u91D1\u730E\u4EBA", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#facc15" },
      ["MAGE" /* MAGE */]: { id: "disc_fh_mag", text: '"\u51B0\u971C\u89C4\u5219\u53D1\u751F\u4E86\u7578\u53D8\uFF0C\u5C0F\u5FC3\u51B0\u9762\uFF01"', speakerName: "\u672F\u58EB", speakerType: "PLAYER", duration: 4e3, priority: 1, color: "#a855f7" }
    },
    disturbance: [
      { id: "disturb_fh_1", text: '"\u51B0\u96EA\u5C06\u81F3..."', speakerName: "\u5F02\u5F62\u51B0\u971C\u4F53", speakerType: "BOSS", duration: 3e3, priority: 2, color: "#bae6fd" }
    ],
    arrival: {
      id: "arrival_fh",
      text: '"\u51DD\u7ED3\u4E8E\u865A\u7A7A\u4E2D\u7684\u5BD2\u51AC\uFF01"',
      speakerName: "\u5F02\u5F62\u51B0\u971C\u4F53",
      speakerType: "BOSS",
      duration: 5e3,
      priority: 3,
      color: "#bae6fd"
    }
  },
  ["NONE" /* NONE */]: { discovery: {}, disturbance: [], arrival: {} }
};

// constants.ts
var TILE_SIZE = 48;
var MAP_WIDTH = 200;
var MAP_HEIGHT = 200;
var CLASS_STATS = {
  ["SAMURAI" /* SAMURAI */]: {
    maxHp: 200,
    speed: 3.8,
    damage: 55,
    fireRate: 450,
    range: 140,
    cooldown: 0,
    skillName: "",
    description: "\u4E1C\u65B9\u5251\u5BA2\u3002\u4EE5\u610F\u5FA1\u5251\uFF0C\u4EE5\u6C14\u5316\u5F62\u3002",
    color: "#0d9488",
    skills: SAMURAI_SKILLS
  },
  ["GUNNER" /* GUNNER */]: {
    maxHp: 250,
    speed: 2.7,
    damage: 45,
    fireRate: 660,
    range: 600,
    cooldown: 0,
    skillName: "",
    description: "\u8D4F\u91D1\u730E\u4EBA\u3002\u6765\u81EA\u8352\u91CE\u7684\u897F\u90E8\u53CC\u67AA\u5BA2\u3002",
    color: "#d97706",
    skills: GUNNER_SKILLS
  },
  ["MAGE" /* MAGE */]: {
    maxHp: 180,
    speed: 3.2,
    damage: 60,
    fireRate: 350,
    range: 550,
    cooldown: 0,
    skillName: "",
    description: "\u7384\u95E8\u672F\u58EB\u3002\u53C2\u609F\u5B87\u5B99\u68EE\u7F57\u4E07\u8C61\uFF0C\u638C\u5F15\u529B\u4E0E\u7B26\u7B93\u3002",
    color: "#a855f7",
    skills: MAGE_SKILLS
  }
};

// src/features/maps/registry.ts
var MAP_SCENE_REGISTRY = {
  ["origin/dragon-platform" /* DRAGON_PLATFORM */]: {
    id: "origin/dragon-platform" /* DRAGON_PLATFORM */,
    code: "origin-00",
    category: "ORIGIN",
    realmIndex: 0,
    displayName: "\u5929\u9F99\u53F0",
    shortName: "\u5929\u9F99\u53F0",
    subtitle: "\u98DE\u5347\u8D77\u70B9",
    terrainType: "DRAGON_PLATFORM" /* DRAGON_PLATFORM */,
    gameMode: "ROGUE" /* ROGUE */,
    nextSceneId: "realm-01/starfall-valley" /* STARFALL_VALLEY */
  },
  ["realm-01/starfall-valley" /* STARFALL_VALLEY */]: {
    id: "realm-01/starfall-valley" /* STARFALL_VALLEY */,
    code: "realm-01",
    category: "ROGUE_REALM",
    realmIndex: 1,
    displayName: "\u7B2C\u4E00\u754C \xB7 \u6674\u663C\u9668\u661F\u8C37",
    shortName: "\u6674\u663C\u9668\u661F\u8C37",
    subtitle: "\u5F52\u5BA2\u521D\u5883",
    terrainType: "GRASSLAND" /* GRASSLAND */,
    gameMode: "ROGUE" /* ROGUE */,
    previousSceneId: "origin/dragon-platform" /* DRAGON_PLATFORM */,
    nextSceneId: "realm-02/glacial-wastes" /* GLACIAL_WASTES */
  },
  ["realm-02/glacial-wastes" /* GLACIAL_WASTES */]: {
    id: "realm-02/glacial-wastes" /* GLACIAL_WASTES */,
    code: "realm-02",
    category: "ROGUE_REALM",
    realmIndex: 2,
    displayName: "\u7B2C\u4E8C\u754C \xB7 \u6781\u5BD2\u5E9F\u571F",
    shortName: "\u6781\u5BD2\u5E9F\u571F",
    subtitle: "\u5BD2\u6E0A\u8FB9\u5883",
    terrainType: "ICE_WORLD" /* ICE_WORLD */,
    gameMode: "ROGUE" /* ROGUE */,
    previousSceneId: "realm-01/starfall-valley" /* STARFALL_VALLEY */
  },
  ["system/training-grid" /* TRAINING_GRID */]: {
    id: "system/training-grid" /* TRAINING_GRID */,
    code: "system-training",
    category: "SYSTEM",
    realmIndex: null,
    displayName: "\u6F14\u6B66\u6821\u9A8C\u573A",
    shortName: "\u6F14\u6B66\u573A",
    subtitle: "\u7CFB\u7EDF\u5730\u56FE",
    terrainType: "TRAINING_GRID" /* TRAINING_GRID */,
    gameMode: "TRAINING" /* TRAINING */
  },
  ["story/hidden-leaf-village" /* STORY_VILLAGE */]: {
    id: "story/hidden-leaf-village" /* STORY_VILLAGE */,
    code: "story-01",
    category: "STORY",
    realmIndex: null,
    displayName: "\u9690\u53F6\u6751",
    shortName: "\u9690\u53F6\u6751",
    subtitle: "\u6545\u4E8B\u5730\u56FE",
    terrainType: "GRASSLAND" /* GRASSLAND */,
    gameMode: "STORY" /* STORY */
  }
};
var getMapScene = (sceneId) => MAP_SCENE_REGISTRY[sceneId];

// src/features/maps/starfall-valley/config.ts
var STARFALL_DEFAULT_SEED = 20260726;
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

// src/features/maps/starfall-valley/validation.ts
var isWalkable = (tile) => tile !== void 0 && tile !== "MOUNTAIN" /* MOUNTAIN */ && tile !== "WATER" /* WATER */;
var floodFill = (map, start, additionallyWalkable = /* @__PURE__ */ new Set()) => {
  const visited = /* @__PURE__ */ new Set();
  const queue = [start];
  let head = 0;
  while (head < queue.length) {
    const current = queue[head++];
    const key = `${current.x},${current.y}`;
    if (visited.has(key)) continue;
    if (!additionallyWalkable.has(key) && !isWalkable(map[current.y]?.[current.x])) continue;
    visited.add(key);
    queue.push(
      { x: current.x + 1, y: current.y },
      { x: current.x - 1, y: current.y },
      { x: current.x, y: current.y + 1 },
      { x: current.x, y: current.y - 1 }
    );
  }
  return visited;
};
var hasPoint = (visited, point) => visited.has(`${point.x},${point.y}`);
var validateStarfallValley = (map) => {
  const sealedReachable = floodFill(map, STARFALL_ANCHORS.spawn);
  const openGateTiles = new Set(STARFALL_BOSS_GATE_TILES.map((tile) => `${tile.x},${tile.y}`));
  const openedReachable = floodFill(map, STARFALL_ANCHORS.spawn, openGateTiles);
  const spawnCanReachHub = hasPoint(sealedReachable, STARFALL_ANCHORS.hub);
  const reachableLeylineCount = [
    STARFALL_ANCHORS.pineLeyline,
    STARFALL_ANCHORS.waterLeyline,
    STARFALL_ANCHORS.steleLeyline
  ].filter((point) => hasPoint(sealedReachable, point)).length;
  const bossSealedBeforeObjectives = !hasPoint(sealedReachable, STARFALL_ANCHORS.boss);
  const bossReachableAfterGateOpens = hasPoint(openedReachable, STARFALL_ANCHORS.boss);
  const messages = [];
  if (!spawnCanReachHub) messages.push("\u51FA\u751F\u70B9\u65E0\u6CD5\u62B5\u8FBE\u5F52\u4E91\u8425\u5730\u3002");
  if (reachableLeylineCount < 3) messages.push(`\u4EC5\u6709 ${reachableLeylineCount}/3 \u4E2A\u9635\u773C\u53EF\u4ECE\u51FA\u751F\u533A\u62B5\u8FBE\u3002`);
  if (!bossSealedBeforeObjectives) messages.push("Boss \u533A\u5728\u5B8C\u6210\u9635\u773C\u524D\u53EF\u88AB\u7ED5\u5165\u3002");
  if (!bossReachableAfterGateOpens) messages.push("\u89E3\u9664\u5C01\u95E8\u540E\u4ECD\u65E0\u6CD5\u62B5\u8FBE Boss \u533A\u3002");
  return {
    passed: spawnCanReachHub && reachableLeylineCount === 3 && bossSealedBeforeObjectives && bossReachableAfterGateOpens,
    spawnCanReachHub,
    reachableLeylineCount,
    bossSealedBeforeObjectives,
    bossReachableAfterGateOpens,
    messages
  };
};

// src/features/maps/starfall-valley/generateStarfallValley.ts
var worldPos = (tile) => ({
  x: tile.x * TILE_SIZE + TILE_SIZE / 2,
  y: tile.y * TILE_SIZE + TILE_SIZE / 2
});
var mulberry32 = (seed) => {
  let state = seed >>> 0;
  return () => {
    state += 1831565813;
    let value = state;
    value = Math.imul(value ^ value >>> 15, value | 1);
    value ^= value + Math.imul(value ^ value >>> 7, value | 61);
    return ((value ^ value >>> 14) >>> 0) / 4294967296;
  };
};
var hash2d = (x, y, seed) => {
  let value = Math.imul(x + seed, 374761393) ^ Math.imul(y - seed, 668265263);
  value = (value ^ value >>> 13) * 1274126177;
  return ((value ^ value >>> 16) >>> 0) / 4294967295;
};
var linePoints = (from, to) => {
  const steps = Math.max(Math.abs(to.x - from.x), Math.abs(to.y - from.y));
  if (steps === 0) return [from];
  return Array.from({ length: steps + 1 }, (_, index) => {
    const t = index / steps;
    return {
      x: Math.round(from.x + (to.x - from.x) * t),
      y: Math.round(from.y + (to.y - from.y) * t)
    };
  });
};
var createEntity = (id, type, tile, extras) => ({
  id,
  type,
  pos: worldPos(tile),
  velocity: { x: 0, y: 0 },
  radius: 24,
  color: "#d6c59b",
  hp: 999,
  maxHp: 999,
  ...extras
});
var generateStarfallValley = (_weather, generationSeed = STARFALL_DEFAULT_SEED) => {
  const random = mulberry32(generationSeed);
  const map = [];
  const elevation = [];
  const seeds = [];
  const groundDetails = [];
  const trees = [];
  const props = [];
  const boats = [];
  const shrines = [];
  const enemies = [];
  const items = [];
  const puddles = [];
  const waterRegions = [];
  for (let y = 0; y < MAP_HEIGHT; y++) {
    const row = [];
    const elevationRow = [];
    const seedRow = [];
    const detailRow = [];
    for (let x = 0; x < MAP_WIDTH; x++) {
      row.push("GRASS" /* GRASS */);
      elevationRow.push(0);
      seedRow.push(hash2d(x, y, generationSeed));
      detailRow.push(null);
    }
    map.push(row);
    elevation.push(elevationRow);
    seeds.push(seedRow);
    groundDetails.push(detailRow);
  }
  const inBounds = (x, y) => x >= 0 && y >= 0 && x < MAP_WIDTH && y < MAP_HEIGHT;
  const setTile = (x, y, tile) => {
    if (inBounds(x, y)) map[y][x] = tile;
  };
  const paintDisk = (center, radius, painter) => {
    for (let offsetY = -radius; offsetY <= radius; offsetY++) {
      for (let offsetX = -radius; offsetX <= radius; offsetX++) {
        const distance = Math.hypot(offsetX, offsetY);
        if (distance <= radius) painter(center.x + offsetX, center.y + offsetY, distance);
      }
    }
  };
  const clearSite = (center, radius, floor) => {
    paintDisk(center, radius, (x, y, distance) => {
      if (!inBounds(x, y)) return;
      map[y][x] = distance <= radius - 1 ? floor : "GRASS" /* GRASS */;
      groundDetails[y][x] = null;
    });
  };
  const paintPath = (points, radius = 2) => {
    for (let index = 0; index < points.length - 1; index++) {
      linePoints(points[index], points[index + 1]).forEach((point) => {
        paintDisk(point, radius, (x, y) => {
          if (!inBounds(x, y)) return;
          map[y][x] = map[y][x] === "WATER" /* WATER */ ? "WOOD_FLOOR" /* WOOD_FLOOR */ : "DIRT_PATH" /* DIRT_PATH */;
          groundDetails[y][x] = null;
        });
      });
    }
  };
  for (let y = 0; y < MAP_HEIGHT; y++) {
    for (let x = 0; x < MAP_WIDTH; x++) {
      const edge = Math.min(x, y, MAP_WIDTH - 1 - x, MAP_HEIGHT - 1 - y);
      const edgeWidth = 7 + Math.floor(hash2d(x >> 2, y >> 2, generationSeed + 11) * 5);
      if (edge < edgeWidth) setTile(x, y, "MOUNTAIN" /* MOUNTAIN */);
    }
  }
  for (let x = 48; x <= 142; x++) {
    const ridgeY = 18 + Math.sin(x * 0.13) * 5 + hash2d(x, 9, generationSeed) * 4;
    for (let y = Math.floor(ridgeY - 4); y <= Math.floor(ridgeY + 3); y++) {
      if (hash2d(x, y, generationSeed + 19) > 0.12) setTile(x, y, "MOUNTAIN" /* MOUNTAIN */);
    }
  }
  [
    { x: 151, y: 57, r: 10 },
    { x: 163, y: 73, r: 8 },
    { x: 149, y: 100, r: 7 }
  ].forEach((shelf) => {
    paintDisk(shelf, shelf.r, (x, y, distance) => {
      if (distance > shelf.r - 2 && hash2d(x, y, generationSeed + 23) > 0.28) {
        setTile(x, y, "MOUNTAIN" /* MOUNTAIN */);
      }
    });
  });
  const lake = { x: 76, y: 111 };
  paintDisk(lake, 22, (x, y, distance) => {
    const raggedEdge = hash2d(x, y, generationSeed + 31) * 3.2;
    if (distance < 19 + raggedEdge) setTile(x, y, "WATER" /* WATER */);
  });
  const riverSpine = [
    { x: 13, y: 75 },
    { x: 31, y: 83 },
    { x: 51, y: 96 },
    lake,
    { x: 87, y: 134 },
    { x: 101, y: 161 },
    { x: 108, y: 190 }
  ];
  for (let index = 0; index < riverSpine.length - 1; index++) {
    linePoints(riverSpine[index], riverSpine[index + 1]).forEach((point, pointIndex) => {
      const width = 3 + Math.round(Math.sin((pointIndex + index * 7) * 0.22));
      paintDisk(point, width, (x, y) => {
        if (map[y]?.[x] !== "MOUNTAIN" /* MOUNTAIN */) setTile(x, y, "WATER" /* WATER */);
      });
    });
  }
  const bossCenter = STARFALL_ANCHORS.boss;
  paintDisk(bossCenter, 27, (x, y, distance) => {
    if (!inBounds(x, y)) return;
    if (distance <= 21) map[y][x] = "SWAMP" /* SWAMP */;
    if (distance >= 23 && distance <= 27) map[y][x] = "MOUNTAIN" /* MOUNTAIN */;
  });
  STARFALL_MAIN_ROUTES.forEach((route) => paintPath(route, 2));
  clearSite(STARFALL_ANCHORS.spawn, 5, "STONE_FLOOR" /* STONE_FLOOR */);
  clearSite(STARFALL_ANCHORS.hub, 7, "DIRT" /* DIRT */);
  clearSite(STARFALL_ANCHORS.pineLeyline, 4, "STONE_FLOOR" /* STONE_FLOOR */);
  clearSite(STARFALL_ANCHORS.waterLeyline, 4, "WOOD_FLOOR" /* WOOD_FLOOR */);
  clearSite(STARFALL_ANCHORS.steleLeyline, 5, "STONE_FLOOR" /* STONE_FLOOR */);
  clearSite(STARFALL_ANCHORS.ascensionCourt, 5, "STONE_FLOOR" /* STONE_FLOOR */);
  clearSite(STARFALL_ANCHORS.bossStaging, 6, "DIRT" /* DIRT */);
  clearSite(STARFALL_ANCHORS.boss, 9, "SWAMP" /* SWAMP */);
  paintDisk(STARFALL_ANCHORS.spawn, 3, (x, y) => {
    if (elevation[y]?.[x] !== void 0) elevation[y][x] = 24;
  });
  [
    { offsetY: 4, height: 6 },
    { offsetY: 3, height: 12 },
    { offsetY: 2, height: 18 },
    { offsetY: 1, height: 24 }
  ].forEach((step) => {
    for (let offsetX = -2; offsetX <= 2; offsetX++) {
      const x = STARFALL_ANCHORS.spawn.x + offsetX;
      const y = STARFALL_ANCHORS.spawn.y + step.offsetY;
      if (elevation[y]?.[x] !== void 0) elevation[y][x] = step.height;
    }
  });
  STARFALL_BOSS_GATE_TILES.forEach(({ x, y }) => setTile(x, y, "MOUNTAIN" /* MOUNTAIN */));
  props.push(createEntity(
    "starfall_reception_altar",
    "prop",
    STARFALL_ANCHORS.spawn,
    {
      subtype: "RECEPTION_ALTAR" /* RECEPTION_ALTAR */,
      propType: "ALTAR" /* ALTAR */,
      propActive: true,
      radius: 62,
      color: "#d5c18d",
      sortY: worldPos(STARFALL_ANCHORS.spawn).y + 85
    }
  ));
  props.push(createEntity(
    "camp_starfall_hub",
    "prop",
    STARFALL_ANCHORS.hub,
    {
      subtype: "CAMPFIRE_SAFE" /* CAMPFIRE_SAFE */,
      propActive: true,
      radius: 28,
      color: "#e17836",
      campId: "starfall_hub",
      locked: false,
      campState: "UNLOCKED",
      interactionType: "PRESS" /* PRESS */
    }
  ));
  const leylineSites = [
    { id: "pine", tile: STARFALL_ANCHORS.pineLeyline, name: "\u542C\u677E\u5CAD \xB7 \u5251\u75D5\u9635\u773C" },
    { id: "water", tile: STARFALL_ANCHORS.waterLeyline, name: "\u7167\u6C34\u6E21 \xB7 \u6C34\u7B26\u9635\u773C" },
    { id: "stele", tile: STARFALL_ANCHORS.steleLeyline, name: "\u85CF\u7891\u6797 \xB7 \u7891\u6587\u9635\u773C" }
  ];
  leylineSites.forEach((site, index) => {
    props.push(createEntity(
      `starfall_node_${site.id}`,
      "prop",
      site.tile,
      {
        subtype: "SPIRIT_CONSOLE" /* SPIRIT_CONSOLE */,
        propType: "ALTAR" /* ALTAR */,
        propActive: true,
        radius: 42,
        color: "#55b8a7",
        interactionType: "PRESS" /* PRESS */,
        swordArrayActive: false,
        customState: "SEALED",
        npcName: site.name,
        targetId: "starfall_boss_gate"
      }
    ));
    props.push(createEntity(
      `starfall_upgrade_${site.id}`,
      "prop",
      { x: site.tile.x + (index === 1 ? -4 : 4), y: site.tile.y + 2 },
      {
        subtype: "LEVEL_ALTAR" /* LEVEL_ALTAR */,
        propType: "ALTAR" /* ALTAR */,
        propActive: true,
        radius: 30,
        color: "#5bb7a9"
      }
    ));
  });
  props.push(createEntity(
    "starfall_ascension_court",
    "prop",
    STARFALL_ANCHORS.ascensionCourt,
    {
      subtype: "ASCENSION_ALTAR" /* ASCENSION_ALTAR */,
      propType: "ALTAR" /* ALTAR */,
      propActive: true,
      radius: 100,
      color: "#7dc7be",
      chargeProgress: 0
    }
  ));
  const bossAltar = createEntity(
    "starfall_boss_shogun_seal",
    "prop",
    STARFALL_ANCHORS.boss,
    {
      subtype: "SHOGUN_SHRINE" /* SHOGUN_SHRINE */,
      propType: "ALTAR" /* ALTAR */,
      propActive: true,
      radius: 72,
      hp: 800,
      maxHp: 800,
      color: "#73564a",
      locked: true,
      customState: "SEALED",
      bossTriggerState: "IDLE" /* IDLE */,
      relatedBossType: STARFALL_BOSS,
      triggerHealth: 800,
      triggerMaxHealth: 800,
      interactionType: "ATTACK" /* ATTACK */
    }
  );
  props.push(bossAltar);
  groundDetails[STARFALL_ANCHORS.boss.y][STARFALL_ANCHORS.boss.x] = {
    type: "SHOGUN_SHRINE" /* SHOGUN_SHRINE */,
    x: TILE_SIZE / 2,
    y: TILE_SIZE / 2,
    scale: 1,
    active: true,
    pos: bossAltar.pos
  };
  const sideCamps = [
    { id: "north", tile: { x: 74, y: 35 } },
    { id: "lake", tile: { x: 71, y: 131 } },
    { id: "ruins", tile: { x: 128, y: 100 } },
    { id: "staging", tile: STARFALL_ANCHORS.bossStaging }
  ];
  sideCamps.forEach((camp, index) => {
    const jittered = {
      x: camp.tile.x + Math.floor(random() * 3) - 1,
      y: camp.tile.y + Math.floor(random() * 3) - 1
    };
    clearSite(jittered, 3, "DIRT" /* DIRT */);
    props.push(createEntity(
      `camp_starfall_${camp.id}`,
      "prop",
      jittered,
      {
        subtype: "CAMPFIRE_SAFE" /* CAMPFIRE_SAFE */,
        propActive: true,
        radius: 24,
        color: "#d8682e",
        campId: `starfall_${camp.id}_${index}`,
        locked: true,
        campState: "LOCKED",
        interactionType: "PRESS" /* PRESS */
      }
    ));
  });
  const westDock = { x: 53, y: 108 };
  const eastDock = { x: 97, y: 112 };
  [westDock, eastDock].forEach((dock, index) => {
    props.push(createEntity(
      `starfall_dock_${index + 1}`,
      "prop",
      dock,
      {
        subtype: "DOCK" /* DOCK */,
        propActive: true,
        radius: 34,
        color: "#7d5638"
      }
    ));
  });
  boats.push(
    createEntity("starfall_boat_west", "boat", { x: 56, y: 109 }, {
      radius: 30,
      color: "#765035",
      rotation: 0
    }),
    createEntity("starfall_boat_east", "boat", { x: 94, y: 112 }, {
      radius: 30,
      color: "#765035",
      rotation: Math.PI
    })
  );
  [
    { id: "heal", tile: { x: 38, y: 63 }, type: "HEAL" /* HEAL */ },
    { id: "gamble", tile: { x: 116, y: 55 }, type: "GAMBLE" /* GAMBLE */ },
    { id: "cooldown", tile: { x: 116, y: 119 }, type: "COOLDOWN" /* COOLDOWN */ }
  ].forEach((site) => {
    clearSite(site.tile, 2, "STONE_FLOOR" /* STONE_FLOOR */);
    shrines.push(createEntity(`starfall_shrine_${site.id}`, "shrine", site.tile, {
      shrineType: site.type,
      shrineUsed: false,
      radius: 28,
      hp: 1,
      maxHp: 1
    }));
  });
  for (let index = 0; index < 12; index++) {
    const base = index % 2 === 0 ? STARFALL_ANCHORS.waterLeyline : STARFALL_ANCHORS.steleLeyline;
    const tile = {
      x: Math.max(12, Math.min(MAP_WIDTH - 12, base.x + Math.floor((random() - 0.5) * 38))),
      y: Math.max(12, Math.min(MAP_HEIGHT - 12, base.y + Math.floor((random() - 0.5) * 34)))
    };
    if (map[tile.y][tile.x] === "GRASS" /* GRASS */) {
      items.push(createEntity(`starfall_resource_${index}`, "item", tile, {
        itemType: "XP_CRYSTAL" /* XP_CRYSTAL */,
        radius: 13,
        value: 20,
        life: 9999,
        hp: 1,
        maxHp: 1,
        color: "#79c9b7"
      }));
    }
  }
  const protectedCenters = [
    STARFALL_ANCHORS.spawn,
    STARFALL_ANCHORS.hub,
    STARFALL_ANCHORS.pineLeyline,
    STARFALL_ANCHORS.waterLeyline,
    STARFALL_ANCHORS.steleLeyline,
    STARFALL_ANCHORS.ascensionCourt,
    STARFALL_ANCHORS.bossStaging,
    STARFALL_ANCHORS.boss
  ];
  const isProtected = (x, y) => protectedCenters.some((center) => Math.hypot(x - center.x, y - center.y) < 8);
  for (let y = 10; y < MAP_HEIGHT - 10; y++) {
    for (let x = 10; x < MAP_WIDTH - 10; x++) {
      const tile = map[y][x];
      const roll = hash2d(x, y, generationSeed + 101);
      if (isProtected(x, y)) continue;
      const nearPine = Math.hypot(x - 92, y - 34) < 34;
      const nearRuins = Math.hypot(x - 137, y - 82) < 37;
      const nearLake = Math.hypot(x - 76, y - 111) < 31;
      if (tile === "GRASS" /* GRASS */) {
        const density = nearRuins ? 0.055 : nearPine ? 0.04 : nearLake ? 0.018 : 9e-3;
        if (roll < density) {
          const treeType = nearLake ? "WILLOW" /* WILLOW */ : nearPine ? "PINE" /* PINE */ : "OAK" /* OAK */;
          trees.push(createEntity(`starfall_tree_${x}_${y}`, "tree", { x, y }, {
            treeType,
            radius: nearRuins ? 25 : 22,
            hp: 420,
            maxHp: 420,
            scale: 0.78 + hash2d(x, y, generationSeed + 303) * 0.28,
            color: nearPine ? "#556b4d" : "#647552"
          }));
        } else if (roll < density + 0.055) {
          const detailRoll = hash2d(x, y, generationSeed + 211);
          groundDetails[y][x] = {
            type: detailRoll < 0.34 ? "GRASS_TUFT" /* GRASS_TUFT */ : detailRoll < 0.68 ? "PEBBLE" /* PEBBLE */ : "FLOWER_YELLOW" /* FLOWER_YELLOW */,
            x: hash2d(x, y, generationSeed + 401) * TILE_SIZE,
            y: hash2d(x, y, generationSeed + 503) * TILE_SIZE,
            scale: 0.55 + detailRoll * 0.35
          };
        }
      }
    }
  }
  for (let index = 0; index < 18; index++) {
    const angle = index / 18 * Math.PI * 2;
    const radius = 17 + index % 3;
    const tile = {
      x: Math.round(bossCenter.x + Math.cos(angle) * radius),
      y: Math.round(bossCenter.y + Math.sin(angle) * radius)
    };
    trees.push(createEntity(`starfall_dead_tree_${index}`, "tree", tile, {
      treeType: "HOLLOW_TREE" /* HOLLOW_TREE */,
      radius: 21,
      hp: 500,
      maxHp: 500,
      scale: 0.78 + index % 4 * 0.07,
      color: "#4f4a3d"
    }));
  }
  const visited = /* @__PURE__ */ new Set();
  for (let y = 0; y < MAP_HEIGHT; y++) {
    for (let x = 0; x < MAP_WIDTH; x++) {
      const key = `${x},${y}`;
      if (map[y][x] !== "WATER" /* WATER */ || visited.has(key)) continue;
      const queue = [{ x, y }];
      visited.add(key);
      let head = 0;
      let minX = x;
      let maxX = x;
      let minY = y;
      let maxY = y;
      while (head < queue.length) {
        const point = queue[head++];
        minX = Math.min(minX, point.x);
        maxX = Math.max(maxX, point.x);
        minY = Math.min(minY, point.y);
        maxY = Math.max(maxY, point.y);
        [
          { x: point.x + 1, y: point.y },
          { x: point.x - 1, y: point.y },
          { x: point.x, y: point.y + 1 },
          { x: point.x, y: point.y - 1 }
        ].forEach((neighbor) => {
          const neighborKey = `${neighbor.x},${neighbor.y}`;
          if (inBounds(neighbor.x, neighbor.y) && map[neighbor.y][neighbor.x] === "WATER" /* WATER */ && !visited.has(neighborKey)) {
            visited.add(neighborKey);
            queue.push(neighbor);
          }
        });
      }
      waterRegions.push({
        minX: minX * TILE_SIZE - TILE_SIZE,
        minY: minY * TILE_SIZE - TILE_SIZE,
        maxX: (maxX + 1) * TILE_SIZE + TILE_SIZE,
        maxY: (maxY + 1) * TILE_SIZE + TILE_SIZE
      });
    }
  }
  const validation = validateStarfallValley(map);
  if (!validation.passed) {
    console.warn("[StarfallValley] Connectivity validation failed", validation.messages);
  }
  return {
    map,
    elevation,
    seeds,
    trees,
    puddles,
    groundDetails,
    boats,
    shrines,
    props,
    waterRegions,
    playerSpawn: worldPos(STARFALL_ANCHORS.spawn),
    enemies,
    items,
    scene: getMapScene("realm-01/starfall-valley" /* STARFALL_VALLEY */),
    regions: STARFALL_REGIONS,
    generationSeed,
    validation
  };
};
// Annotate the CommonJS export names for ESM import in node:
0 && (module.exports = {
  generateStarfallValley
});
