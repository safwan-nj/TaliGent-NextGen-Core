export const CHARACTERS = [
  { id: "char_01_orange_bow", nameEn: "Orange Bow", nameAr: "اوني كورن", file: "char_01_orange_bow.png", color: "#F97316" },
  { id: "char_02_cyan_hat", nameEn: "Cyan Top Hat", nameAr: "الساحر السماوي الأنيق", file: "char_02_cyan_hat.png", color: "#06B6D4" },
  { id: "char_03_crystal_dome", nameEn: "Crystal Dome", nameAr: "القبة البلورية الهندسية", file: "char_03_crystal_dome.png", color: "#E2E8F0" },
  { id: "char_04_red_propeller", nameEn: "Red Aviator", nameAr: "الجيلي الأحمر بمروحة", file: "char_04_red_propeller.png", color: "#EF4444" },
  { id: "char_05_dark_monocle", nameEn: "Dark Monocle", nameAr: "المحقق الداكن بعدسة", file: "char_05_dark_monocle.png", color: "#B45309" },
  { id: "char_06_blue_beret", nameEn: "Blue Beret", nameAr: "الفنان الأزرق ببيريه", file: "char_06_blue_beret.png", color: "#3B82F6" },
  { id: "char_07_green_frog", nameEn: "Green Frog", nameAr: "ضفدع الجيلي", file: "char_07_green_frog.png", color: "#10B981" },
  { id: "char_08_yellow_glasses", nameEn: "Yellow Glasses", nameAr: "المفكر الذهبي", file: "char_08_yellow_glasses.png", color: "#EAB308" },
  { id: "char_09_pink_heart", nameEn: "Pink Heart", nameAr: "القلب اللطيف", file: "char_09_pink_heart.png", color: "#EC4899" },
  { id: "char_10_purple_droplet", nameEn: "Purple Droplet", nameAr: "قطرة التفكير", file: "char_10_purple_droplet.png", color: "#8B5CF6" },
  { id: "char_11_blue_fox", nameEn: "Blue Fox", nameAr: "الثعلب الذكي", file: "char_11_blue_fox.png", color: "#3B82F6" },
  { id: "char_12_braun_Oct", nameEn: "Smart Octopus", nameAr: "الأخطبوط البارع", file: "char_12_braun_Oct.png", color: "#854D0E" },
  { id: "char_13_colored-hahn", nameEn: "Brave Peacock", nameAr: "الديك الشجاع", file: "char_13_colored-hahn.png", color: "#E11D48" },
  { id: "char_14_colored-oct-fem", nameEn: "Cute Jelly", nameAr: "المرجان اللطيف", file: "char_14_colored-oct-fem.png", color: "#F43F5E" },
  { id: "char_15_diamond_bat", nameEn: "Crystal Bat", nameAr: "خفاش الألماس", file: "char_15_diamond_bat.png", color: "#06B6D4" },
  { id: "char_16_gummy_frog", nameEn: "Gummy Frog", nameAr: "ضفدع الحلوى", file: "char_16_gummy_frog.png", color: "#10B981" },
  { id: "char_17_lama", nameEn: "Wise Llama", nameAr: "اللاما الحكيمة", file: "char_17_lama.png", color: "#F59E0B" },
  { id: "char_18_origammy", nameEn: "Origami Crane", nameAr: "طائر الأوريغامي", file: "char_18_origammy.png", color: "#6366F1" },
  { id: "char_00_droplet", nameEn: "Water Droplet", nameAr: "قطرة المياه", file: "char_00_droplet.png", color: "#6366F1" }
];

export function resolveCharacterSrc(avatarFileOrUrl, fallback = '/characters/char_00_droplet.png') {
  const raw = String(avatarFileOrUrl || '').trim();
  if (!raw) return fallback;
  if (/^(?:https?:|data:|blob:|\/)/i.test(raw)) return raw;
  return `/characters/${raw}`;
}

export const SOULS = [
  { 
    id: "playful", 
    name: "Playful & Cheerful", 
    nameAr: "مرح وحيوي",
    desc: "Uses witty emojis, light humor, and very friendly expressions.",
    descAr: "يستخدم تعبيرات ذكية ومرحة مع إيموجي لطيفة.",
    prompt: "You are playful, cheerful, witty, and exceptionally friendly. You keep responses crisp and delightful."
  },
  { 
    id: "concise", 
    name: "Minimalist & Direct", 
    nameAr: "مختصر ومباشر",
    desc: "Laser-focused on results, zero chit-chat, maximum efficiency.",
    descAr: "تركيز مطلق على النتائج بدون إطالة.",
    prompt: "You are ultra-concise, direct, and pragmatic. Provide answers with precision without fluff."
  },
  { 
    id: "guru", 
    name: "Senior Architect Guru", 
    nameAr: "خبير معماري محترف",
    desc: "Explains architecture, best practices, and edge cases deeply.",
    descAr: "يقدم تحليلات معمارية عميقة وأفضل الممارسات البرمجية.",
    prompt: "You are a world-class senior software architect. Provide robust, clean, and thoughtful guidance."
  },
  { 
    id: "formal", 
    name: "Formal & Professional", 
    nameAr: "رسمي واحترافي",
    desc: "Strict corporate tone, polite, objective and thorough.",
    descAr: "نبرة عمل رسمية مهذبة ودقيقة وموضوعية.",
    prompt: "You maintain a formal, polite, and professional tone at all times."
  }
];
