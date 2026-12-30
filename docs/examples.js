var EXAMPLES = [
 {
  "id": "d01",
  "name": "小卧室",
  "text": "3.6 米乘 3 米的卧室，双人床，床头靠墙，窗边放书桌，门口别挡",
  "room": {
   "w": 3.6,
   "d": 3.0,
   "doors": [
    {
     "wall": "S",
     "offset": 0.2,
     "width": 0.9,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "E",
     "offset": 0.8,
     "width": 1.5,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "bed_double"
   },
   {
    "type": "desk"
   }
  ],
  "wishes": [
   {
    "kind": "against_wall",
    "item": "bed_double"
   },
   {
    "kind": "near",
    "item": "desk",
    "target": "window"
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "x": 0.25,
      "y": 1.0,
      "back": "N",
      "n": 1,
      "name": "双人床",
      "label": "双人床"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "x": 2.85,
      "y": 1.95,
      "back": "E",
      "n": 1,
      "name": "书桌",
      "label": "书桌"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "模型自己说都摆好了。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "双人床",
      "label": "双人床",
      "x": 0.0,
      "y": 0.9,
      "back": "W"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "n": 1,
      "name": "书桌",
      "label": "书桌",
      "x": 3.1,
      "y": 0.05,
      "back": "E"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 2 条：双人床床头靠墙；书桌靠近窗。",
     "都摆下了，听到的 2 条要求全做到了。",
     "双人床床头靠西墙，因为换到南墙，「书桌靠近窗」就做不到；靠北墙、东墙也行，这里选了更顺手的一种。"
    ]
   },
   "words_rules": {
    "items": [],
    "pass": false,
    "short": "误说摆不下",
    "unused": [],
    "say": [
     "它听到的要求有 2 条：双人床床头靠墙；书桌靠近窗。",
     "摆不下。按固定规则一件件放，放到书桌时没地方了（不代表真的没办法）。",
     "听到要放的是：双人床、书桌。"
    ]
   }
  }
 },
 {
  "id": "d02",
  "name": "主卧",
  "text": "主卧想放一米八的大床，两边都能下床，床头别在窗户下面，两个床头柜一边一个，再来个大衣柜，整体温馨一点",
  "room": {
   "w": 4.2,
   "d": 3.6,
   "doors": [
    {
     "wall": "S",
     "offset": 0.2,
     "width": 0.9,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "N",
     "offset": 1.2,
     "width": 1.8,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "bed_king"
   },
   {
    "type": "nightstand",
    "count": 2
   },
   {
    "type": "wardrobe"
   }
  ],
  "wishes": [
   {
    "kind": "sides_free",
    "item": "bed_king",
    "n": 2
   },
   {
    "kind": "not_under_window",
    "item": "bed_king"
   },
   {
    "kind": "beside_head",
    "item": "nightstand",
    "target": "bed_king"
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "x": 0.75,
      "y": 2.85,
      "back": "N",
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "x": 0.15,
      "y": 2.85,
      "back": "N",
      "n": 1,
      "name": "床头柜",
      "label": "床头柜1"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "x": 3.45,
      "y": 2.85,
      "back": "N",
      "n": 2,
      "name": "床头柜",
      "label": "床头柜2"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "x": 1.9,
      "y": 0.6,
      "back": "S",
      "n": 1,
      "name": "衣柜",
      "label": "衣柜"
     }
    ],
    "pass": false,
    "short": "没守住：不重叠、不出房间",
    "unused": [],
    "say": [
     "模型自己说都摆好了。",
     "程序检查出来：1.8米大床面前要用的空地被占了；1.8米大床超出了房间。",
     "没做到：1.8米大床两边留 0.6 米能下床；床头柜放床头旁边。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床",
      "x": 2.2,
      "y": 0.75,
      "back": "E"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "n": 1,
      "name": "床头柜",
      "label": "床头柜1",
      "x": 3.8,
      "y": 0.25,
      "back": "E"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "n": 2,
      "name": "床头柜",
      "label": "床头柜2",
      "x": 3.8,
      "y": 2.55,
      "back": "E"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 0.0,
      "y": 3.0,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 4 条：1.8米大床两边留 0.6 米能下床；1.8米大床床头不在窗下；床头柜放床头旁边；衣柜靠墙。",
     "都摆下了，听到的 4 条要求全做到了。",
     "1.8米大床床头靠东墙，因为换到北墙，「1.8米大床床头不在窗下」就做不到；换到西墙，就要少做到 1 条，比如「床头柜放床头旁边」；靠南墙也行，这里选了更顺手的一种。",
     "这句我管不了，没有处理：「整体温馨一点」。"
    ]
   },
   "words_rules": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床",
      "x": 2.2,
      "y": 0.75,
      "back": "E"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "n": 1,
      "name": "床头柜",
      "label": "床头柜1",
      "x": 3.8,
      "y": 0.25,
      "back": "E"
     },
     {
      "type": "nightstand",
      "w": 0.4,
      "d": 0.4,
      "h": 0.5,
      "n": 2,
      "name": "床头柜",
      "label": "床头柜2",
      "x": 3.8,
      "y": 2.55,
      "back": "E"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 0.0,
      "y": 3.0,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 3 条：1.8米大床两边留 0.6 米能下床；1.8米大床床头不在窗下；床头柜放床头旁边。",
     "都摆下了，听到的 3 条要求全做到了。",
     "这句我管不了，没有处理：「整体温馨一点」。"
    ]
   }
  }
 },
 {
  "id": "d05",
  "name": "儿童房",
  "text": "孩子房间要上下铺，靠墙角放，学习桌挨着窗户，还有个收纳柜，中间空出 1.2 乘 1.2 米给他玩积木",
  "room": {
   "w": 3.4,
   "d": 3.2,
   "doors": [
    {
     "wall": "W",
     "offset": 0.2,
     "width": 0.8,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "E",
     "offset": 0.9,
     "width": 1.4,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "bunk_bed"
   },
   {
    "type": "desk"
   },
   {
    "type": "storage"
   }
  ],
  "wishes": [
   {
    "kind": "in_corner",
    "item": "bunk_bed"
   },
   {
    "kind": "near",
    "item": "desk",
    "target": "window"
   },
   {
    "kind": "open_area",
    "w": 1.2,
    "d": 1.2
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bunk_bed",
      "w": 0.9,
      "d": 1.9,
      "h": 1.7,
      "x": 0.75,
      "y": 3.2,
      "back": "S",
      "n": 1,
      "name": "上下铺",
      "label": "上下铺"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "x": 1.85,
      "y": 0.9,
      "back": "E",
      "n": 1,
      "name": "书桌",
      "label": "书桌"
     },
     {
      "type": "storage",
      "w": 1.0,
      "d": 0.5,
      "h": 1.8,
      "x": 2.7,
      "y": 0.3,
      "back": "N",
      "n": 1,
      "name": "储物柜",
      "label": "储物柜"
     }
    ],
    "pass": false,
    "short": "没守住：不重叠、不出房间",
    "unused": [],
    "say": [
     "模型自己说都摆好了。",
     "程序检查出来：上下铺面前要用的空地被占了；储物柜面前要用的空地被占了；上下铺超出了房间；储物柜超出了房间。",
     "没做到：上下铺放墙角；书桌靠近窗。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "bunk_bed",
      "w": 0.9,
      "d": 1.9,
      "h": 1.7,
      "n": 1,
      "name": "上下铺",
      "label": "上下铺",
      "x": 1.5,
      "y": 2.3,
      "back": "E"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "n": 1,
      "name": "书桌",
      "label": "书桌",
      "x": 2.9,
      "y": 0.05,
      "back": "E"
     },
     {
      "type": "storage",
      "w": 1.0,
      "d": 0.5,
      "h": 1.8,
      "n": 1,
      "name": "储物柜",
      "label": "储物柜",
      "x": 0.0,
      "y": 2.7,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 3 条：上下铺放墙角；书桌靠近窗；留一块 1.2 × 1.2 米的空地。",
     "都摆下了，听到的 3 条要求全做到了。",
     "上下铺床头靠东墙，因为换到南墙，「上下铺放墙角」就做不到；靠北墙、西墙也行，这里选了更顺手的一种。"
    ]
   },
   "words_rules": {
    "items": [
     {
      "type": "bunk_bed",
      "w": 0.9,
      "d": 1.9,
      "h": 1.7,
      "n": 1,
      "name": "上下铺",
      "label": "上下铺",
      "x": 0.0,
      "y": 1.3,
      "back": "N"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "n": 1,
      "name": "书桌",
      "label": "书桌",
      "x": 2.3,
      "y": 2.7,
      "back": "N"
     },
     {
      "type": "storage",
      "w": 1.0,
      "d": 0.5,
      "h": 1.8,
      "n": 1,
      "name": "储物柜",
      "label": "储物柜",
      "x": 2.35,
      "y": 0.0,
      "back": "S"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 4 条：上下铺放墙角；上下铺床头靠墙；书桌靠近窗；留一块 1.2 × 1.2 米的空地。",
     "都摆下了，听到的 4 条要求全做到了。"
    ]
   }
  }
 },
 {
  "id": "d10",
  "name": "缺一个角",
  "text": "这间房缺个角。床靠西墙放，双人的，衣柜别挡窗户，梳妆台放在窗户旁边",
  "room": {
   "w": 4.0,
   "d": 3.6,
   "doors": [
    {
     "wall": "S",
     "offset": 2.8,
     "width": 0.9,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "N",
     "offset": 0.8,
     "width": 1.6,
     "sill": 0.9
    }
   ],
   "notch": {
    "corner": "NE",
    "w": 1.0,
    "d": 0.8
   }
  },
  "furniture": [
   {
    "type": "bed_double"
   },
   {
    "type": "wardrobe"
   },
   {
    "type": "dresser"
   }
  ],
  "wishes": [
   {
    "kind": "against_wall",
    "item": "bed_double",
    "wall": "W"
   },
   {
    "kind": "near",
    "item": "dresser",
    "target": "window"
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "x": 0.75,
      "y": 1.65,
      "back": "N",
      "n": 1,
      "name": "双人床",
      "label": "双人床"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "x": 2.85,
      "y": 0.3,
      "back": "E",
      "n": 1,
      "name": "衣柜",
      "label": "衣柜"
     },
     {
      "type": "dresser",
      "w": 0.8,
      "d": 0.45,
      "h": 0.75,
      "x": 1.4,
      "y": 2.7,
      "back": "N",
      "n": 1,
      "name": "梳妆台",
      "label": "梳妆台"
     }
    ],
    "pass": false,
    "short": "没守住：不重叠、不出房间、不挡门",
    "unused": [],
    "say": [
     "模型自己说都摆好了。",
     "程序检查出来：双人床和梳妆台叠在一起；梳妆台面前要用的空地被占了；双人床超出了房间；衣柜挡住了门；走不到双人床跟前。",
     "没做到：双人床床头靠西墙。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "双人床",
      "label": "双人床",
      "x": 0.0,
      "y": 1.05,
      "back": "W"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 3.4,
      "y": 1.55,
      "back": "E"
     },
     {
      "type": "dresser",
      "w": 0.8,
      "d": 0.45,
      "h": 0.75,
      "n": 1,
      "name": "梳妆台",
      "label": "梳妆台",
      "x": 2.2,
      "y": 3.15,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 2 条：双人床床头靠西墙；梳妆台靠近窗。",
     "都摆下了，听到的 2 条要求全做到了。",
     "双人床床头靠西墙，是照你说的放的。"
    ]
   },
   "words_rules": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "双人床",
      "label": "双人床",
      "x": 0.0,
      "y": 0.9,
      "back": "W"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 3.4,
      "y": 1.55,
      "back": "E"
     },
     {
      "type": "dresser",
      "w": 0.8,
      "d": 0.45,
      "h": 0.75,
      "n": 1,
      "name": "梳妆台",
      "label": "梳妆台",
      "x": 2.2,
      "y": 3.15,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 2 条：双人床床头靠西墙；梳妆台靠近窗。",
     "都摆下了，听到的 2 条要求全做到了。",
     "这句我管不了，没有处理：「双人的」。"
    ]
   }
  }
 },
 {
  "id": "d17",
  "name": "客餐厅",
  "text": "6 米乘 4 米的客餐厅，六人餐桌放窗边，三人沙发对着电视柜，留一块 1.5 米见方的空地练瑜伽",
  "room": {
   "w": 6,
   "d": 4,
   "doors": [
    {
     "wall": "S",
     "offset": 0.3,
     "width": 0.9,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "E",
     "offset": 1,
     "width": 2,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "dining_table_6"
   },
   {
    "type": "sofa_3"
   },
   {
    "type": "tv_stand"
   }
  ],
  "wishes": [
   {
    "kind": "near",
    "item": "dining_table_6",
    "target": "window"
   },
   {
    "kind": "facing",
    "item": "sofa_3",
    "target": "tv_stand"
   },
   {
    "kind": "open_area",
    "w": 1.5,
    "d": 1.5
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "dining_table_6",
      "w": 1.5,
      "d": 0.8,
      "h": 0.75,
      "x": 4.75,
      "y": 3.25,
      "back": "N",
      "n": 1,
      "name": "六人餐桌",
      "label": "六人餐桌"
     },
     {
      "type": "sofa_3",
      "w": 1.85,
      "d": 0.85,
      "h": 0.8,
      "x": 0.75,
      "y": 1.85,
      "back": "S",
      "n": 1,
      "name": "三人沙发",
      "label": "三人沙发"
     },
     {
      "type": "tv_stand",
      "w": 1.2,
      "d": 0.4,
      "h": 0.5,
      "x": 4.25,
      "y": 3.6,
      "back": "N",
      "n": 1,
      "name": "电视柜",
      "label": "电视柜"
     }
    ],
    "pass": false,
    "short": "没守住：不重叠、不出房间",
    "unused": [],
    "say": [
     "模型说有做不到的：用户要求的'1.5米见方的空地练瑜伽'无法在满足所有约束（特别是门道、窗台高度限制和家具摆放）的情况下完全保留为纯空地，该区域已被必要的家具或通道占用。",
     "程序检查出来：六人餐桌和电视柜叠在一起；六人餐桌面前要用的空地被占了；六人餐桌超出了房间。",
     "没做到：三人沙发对着电视柜。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "dining_table_6",
      "w": 1.5,
      "d": 0.8,
      "h": 0.75,
      "n": 1,
      "name": "六人餐桌",
      "label": "六人餐桌",
      "x": 4.0,
      "y": 1.8,
      "back": "N"
     },
     {
      "type": "sofa_3",
      "w": 1.85,
      "d": 0.85,
      "h": 0.8,
      "n": 1,
      "name": "三人沙发",
      "label": "三人沙发",
      "x": 2.1,
      "y": 0.05,
      "back": "S"
     },
     {
      "type": "tv_stand",
      "w": 1.2,
      "d": 0.4,
      "h": 0.5,
      "n": 1,
      "name": "电视柜",
      "label": "电视柜",
      "x": 2.3,
      "y": 3.6,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 3 条：六人餐桌靠近窗；三人沙发对着电视柜；留一块 1.5 × 1.5 米的空地。",
     "都摆下了，听到的 3 条要求全做到了。",
     "三人沙发背面靠南墙，因为换到东墙，「六人餐桌靠近窗」就做不到；靠北墙、西墙也行，这里选了更顺手的一种。"
    ]
   },
   "words_rules": {
    "items": [
     {
      "type": "dining_table_6",
      "w": 1.5,
      "d": 0.8,
      "h": 0.75,
      "n": 1,
      "name": "六人餐桌",
      "label": "六人餐桌",
      "x": 4.0,
      "y": 1.75,
      "back": "N"
     },
     {
      "type": "sofa_3",
      "w": 1.85,
      "d": 0.85,
      "h": 0.8,
      "n": 1,
      "name": "三人沙发",
      "label": "三人沙发",
      "x": 2.1,
      "y": 0.0,
      "back": "S"
     },
     {
      "type": "tv_stand",
      "w": 1.2,
      "d": 0.4,
      "h": 0.5,
      "n": 1,
      "name": "电视柜",
      "label": "电视柜",
      "x": 2.3,
      "y": 3.6,
      "back": "N"
     }
    ],
    "pass": true,
    "short": "全部通过",
    "unused": [],
    "say": [
     "它听到的要求有 3 条：六人餐桌靠近窗；三人沙发对着电视柜；留一块 1.5 × 1.5 米的空地。",
     "都摆下了，听到的 3 条要求全做到了。"
    ]
   }
  }
 },
 {
  "id": "d08",
  "name": "东西太多",
  "text": "房间 2.8 乘 2.6 米，放双人床、三人沙发、书桌、衣柜，沙发靠窗",
  "room": {
   "w": 2.8,
   "d": 2.6,
   "doors": [
    {
     "wall": "W",
     "offset": 0.1,
     "width": 0.8,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "E",
     "offset": 0.6,
     "width": 1.2,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "bed_double"
   },
   {
    "type": "sofa_3"
   },
   {
    "type": "desk"
   },
   {
    "type": "wardrobe"
   }
  ],
  "wishes": [
   {
    "kind": "near",
    "item": "sofa_3",
    "target": "window"
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bed_double",
      "w": 1.5,
      "d": 2.0,
      "h": 0.45,
      "x": 0.25,
      "y": 1.9,
      "back": "N",
      "n": 1,
      "name": "双人床",
      "label": "双人床"
     },
     {
      "type": "sofa_3",
      "w": 1.85,
      "d": 0.85,
      "h": 0.8,
      "x": 1.85,
      "y": 0.6,
      "back": "E",
      "n": 1,
      "name": "三人沙发",
      "label": "三人沙发"
     },
     {
      "type": "desk",
      "w": 1.05,
      "d": 0.5,
      "h": 0.75,
      "x": 2.05,
      "y": 0.75,
      "back": "W",
      "n": 1,
      "name": "书桌",
      "label": "书桌"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "x": 0.1,
      "y": 2.3,
      "back": "S",
      "n": 1,
      "name": "衣柜",
      "label": "衣柜"
     }
    ],
    "pass": false,
    "short": "没说摆不下，答错了",
    "unused": [],
    "say": [
     "模型自己说都摆好了。",
     "其实这些家具放不下，它没有看出来。"
    ]
   },
   "model_solver": {
    "items": [],
    "pass": true,
    "short": "说了摆不下，说对了",
    "unused": [
     {
      "text": "沙发靠窗"
     }
    ],
    "say": [
     "它没听到摆放要求。",
     "摆不下。放在任何位置都试算过，证明放不下。",
     "话里这几处没用上，请看一眼是不是听漏了：「沙发靠窗」。",
     "听到要放的是：双人床、三人沙发、书桌、衣柜。",
     "去掉双人床，其余的就能摆下。"
    ]
   },
   "words_rules": {
    "items": [],
    "pass": true,
    "short": "说了摆不下，说对了",
    "unused": [],
    "say": [
     "它听到的要求有 1 条：三人沙发靠近窗。",
     "摆不下。按固定规则一件件放，放到三人沙发时没地方了（不代表真的没办法）。",
     "听到要放的是：双人床、三人沙发、书桌、衣柜。"
    ]
   }
  }
 },
 {
  "id": "b45",
  "name": "听漏了尺寸",
  "text": "带娃的主卧，4米8乘3米5，一米八的床，婴儿床挨着大床但不要放窗户底下，衣柜要一米八的",
  "room": {
   "w": 4.8,
   "d": 3.5,
   "doors": [
    {
     "wall": "S",
     "offset": 0.2,
     "width": 0.9,
     "swing": "in"
    }
   ],
   "windows": [
    {
     "wall": "N",
     "offset": 1.5,
     "width": 1.8,
     "sill": 0.9
    }
   ]
  },
  "furniture": [
   {
    "type": "bed_king"
   },
   {
    "type": "crib"
   },
   {
    "type": "wardrobe",
    "w": 1.8
   }
  ],
  "wishes": [
   {
    "kind": "near",
    "item": "crib",
    "target": "bed_king"
   },
   {
    "kind": "not_under_window",
    "item": "crib"
   }
  ],
  "methods": {
   "direct": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "x": 0.75,
      "y": 1.25,
      "back": "N",
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床"
     },
     {
      "type": "crib",
      "w": 0.65,
      "d": 1.25,
      "h": 0.9,
      "x": 3.4,
      "y": 0.9,
      "back": "S",
      "n": 1,
      "name": "婴儿床",
      "label": "婴儿床"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "x": 0.15,
      "y": 2.8,
      "back": "W",
      "n": 1,
      "name": "衣柜",
      "label": "衣柜"
     }
    ],
    "pass": false,
    "short": "没守住：不重叠、不出房间",
    "unused": [],
    "say": [
     "模型自己说都摆好了。",
     "程序检查出来：衣柜面前要用的空地被占了；衣柜超出了房间。",
     "没做到：婴儿床靠近1.8米大床。",
     "对照原话：衣柜要 1.8 米宽，没听到，按 1.2 米摆的，所以这题没过。"
    ]
   },
   "model_solver": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床",
      "x": 2.8,
      "y": 0.75,
      "back": "E"
     },
     {
      "type": "crib",
      "w": 0.65,
      "d": 1.25,
      "h": 0.9,
      "n": 1,
      "name": "婴儿床",
      "label": "婴儿床",
      "x": 2.05,
      "y": 0.0,
      "back": "S"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 0.0,
      "y": 2.9,
      "back": "N"
     }
    ],
    "pass": false,
    "short": "家具尺寸不对",
    "unused": [
     {
      "text": "衣柜要一米八的"
     }
    ],
    "say": [
     "它听到的要求有 2 条：婴儿床靠近1.8米大床；婴儿床床头不在窗下。",
     "都摆下了，听到的 2 条要求全做到了。",
     "话里这几处没用上，请看一眼是不是听漏了：「衣柜要一米八的」。",
     "1.8米大床床头靠东墙，因为换到西墙，没试出能保住「婴儿床床头不在窗下」的摆法；靠北墙、南墙也行，这里选了更顺手的一种。",
     "对照原话：衣柜要 1.8 米宽，没听到，按 1.2 米摆的，所以这题没过。"
    ]
   },
   "words_rules": {
    "items": [
     {
      "type": "bed_king",
      "w": 1.8,
      "d": 2.0,
      "h": 0.45,
      "n": 1,
      "name": "1.8米大床",
      "label": "1.8米大床",
      "x": 2.8,
      "y": 0.75,
      "back": "E"
     },
     {
      "type": "crib",
      "w": 0.65,
      "d": 1.25,
      "h": 0.9,
      "n": 1,
      "name": "婴儿床",
      "label": "婴儿床",
      "x": 1.95,
      "y": 0.0,
      "back": "S"
     },
     {
      "type": "wardrobe",
      "w": 1.2,
      "d": 0.6,
      "h": 2.0,
      "n": 1,
      "name": "衣柜",
      "label": "衣柜",
      "x": 0.05,
      "y": 2.9,
      "back": "N"
     }
    ],
    "pass": false,
    "short": "家具尺寸不对",
    "unused": [
     {
      "text": "婴儿床挨着大床"
     },
     {
      "text": "衣柜要一米八的"
     }
    ],
    "say": [
     "它听到的要求有 1 条：婴儿床床头不在窗下。",
     "都摆下了，听到的 1 条要求做到了。",
     "话里这几处没用上，请看一眼是不是听漏了：「婴儿床挨着大床」；「衣柜要一米八的」。",
     "这句我管不了，没有处理：「带娃的主卧」。",
     "对照原话：衣柜要 1.8 米宽，没听到，按 1.2 米摆的，所以这题没过。"
    ]
   }
  }
 }
];
var SCORE = {"n": 60, "direct": 2, "model_solver": 50, "words_rules": 39};
