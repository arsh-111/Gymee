// Which Z-Anatomy meshes the body keeps, and what each one is.
// Names carry the side as the last letter: "r" right, "l" left, none for the midline.
// Only right and midline parts are kept; the left half is mirrored at runtime.

/** Muscle groups the player colours (the training groups in the owner's brief). */
export const MUSCLE_RULES = [
  ["chest", /pectoralis_major/],
  ["frontdelts", /^clavicular_part_of_deltoid/],
  ["delts", /^acromial_part_of_deltoid/],
  ["reardelts", /^scapular_spinal_part_of_deltoid/],
  // Trapezius parts are sorted by position in `trapeziusGroup`, not by name.
  ["trapezius", /part_of_trapezius_muscle$/],
  ["upperback", /^rhomboid_(major|minor)/],
  ["lats", /^(latissimus_dorsi|teres_major)/],
  ["cuff", /^(infraspinatus|supraspinatus|teres_minor)/],
  ["lowback", /^(iliocostalis_(lumborum|thoracis)|longissimus_thoracis|spinalis_thoracis)/],
  ["abs", /^(rectus_abdominis|linea_alba)/],
  ["obliques", /^external_abdominal_oblique/],
  ["serratus", /^serratus_anterior/],
  ["biceps", /^((long|short)_head_of_biceps_brachii|brachialis_muscle)/],
  ["triceps", /^((long|lateral|medial)_head_of_triceps_brachii|anconeus)/],
  [
    "forearms",
    /^(brachioradialis|extensor_carpi_radialis_(longus|brevis)|extensor_digitorum$|extensor_digiti_minimi$|humeral_head_of_extensor_carpi_ulnaris|flexor_carpi_radialis|palmaris_longus|humeral_head_of_flexor_carpi_ulnaris|humero-ulnar_head_of_flexor_digitorum_superficialis|radial_head_of_flexor_digitorum_superficialis|superficial_head_of_pronator_teres|abductor_pollicis_longus|extensor_pollicis_(brevis|longus))/,
  ],
  ["glutes", /^gluteus_maximus/],
  ["abductors", /^(gluteus_medius|tensor_fasciae_latae|iliotibial_tract)/],
  ["quads", /^(rectus_femoris|vastus_(lateralis|medialis))/],
  // Known trap: "Semispinalis" is a neck and back muscle, never a hamstring.
  ["hams", /^((long|short)_head_of_biceps_femoris|semitendinosus|semimembranosus)_?/],
  ["calves", /^((lateral|medial)_head_of_gastrocnemius|soleus|calcaneal_tendon)/],
  ["hipflexors", /^(sartorius|iliacus|psoas_major)/],
  ["adductors", /^(adductor_(longus|magnus)|gracilis|pectineus)/],
  [
    "neck",
    /^(sternocleidomastoid|splenius_capitis|levator_scapulae|scalenus_(anterior|medius|posterior)|semispinalis_capitis|omohyoid|sternohyoid)/,
  ],
  ["shin", /^(tibialis_anterior|extensor_digitorum_longus$|fibularis_(longus|brevis)|extensor_hallucis_longus$)/],
  // Fills the gaps between ribs; drawn but never part of a training group.
  ["other", /^external_intercostal_muscles/],
];

/** Parts that are wrappings, not muscle: dropped whatever group they look like. */
const DROPPED = /(bursa|sheath|fascia|septum|retinacul|aponeurosis|ligament|tendinous_arch|cross_section)/;

const BONE_RULE =
  /^(hip_bone|sacrum|coccyx|vertebra_[clt]\d+|atlas_c1|axis_c2|(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth)_rib|costal_cartilage_of_\w+_rib|manubrium_of_sternum|body_of_sternum|xiphoid_process|clavicle|scapula|humerus|radius|ulna|femur|patella|tibia|fibula)$/;

const SKIN_RULES = [
  [
    "head",
    /^(frontal|temporal|parietal|occipital|mastoid|buccal|mental|oral|zygomatic|orbital|nasal|infra-orbital|parotideomasseteric|auricular)_region$|^(angle_of_mouth|labial_commissure|philtrum|tubercle_of_upper_lip|nasolabial_sulcus|mentolabial_sulcus|eyebrow|helix|antihelix|crura_of_antihelix|tragus|antitragus|lobule_of_auricle|concha_of_auricle|cavity_of_concha|cymba_conchae|scapha|triangular_fossa|fossa_antihelica|eminentia_\w+|posterior_auricular_groove|anterior_notch_of_auricle|apex_of_auricle|intertragic_incisure|auricular_tubercle)$/,
  ],
  [
    "hand",
    /^(palm|dorsum_of_hand|dorsal_surfaces_of_digits_of_hand|palmar_surfaces_of_digits_of_hand|anterior_region_of_wrist|posterior_region_of_wrist|radial_foveola|perionyx)$/,
  ],
  [
    "foot",
    /^(dorsum_of_foot|sole|heel_region|metatarsal_region|hallucial_eminence|medial_border_of_foot|lateral_border_of_foot|(lateral|medial)_part_of_longitudinal_arch_of_foot|(distal|proximal)_transverse_arch_of_foot|dorsal_surfaces_of_digits_of_foot|plantar_surfaces_of_digits_of_foot|perionyx_foot|medial_malleolus|lateral_malleolus|(lateral|medial)_retromalleolar_region|anterior_region_of_ankle)$/,
  ],
];

const HAIR_RULE = /^(hairs_of_head|hairs_of_eyebrow|eyelashes)$/;
const NAIL_RULE = /^(nail_plate|nail_plate_foot)$/;

/** Splits "Femurr" into { base: "femur", side: "r" }; midline names have side "m". */
export function splitName(raw) {
  const name = raw.replace(/[()]/g, "").trim();
  const last = name.at(-1);
  if (last === "r" || last === "l") {
    const base = name.slice(0, -1).toLowerCase();
    // A real midline name can end in r or l too ("Linea_alba" does not, "Diaphragm" ends in m).
    return { base, side: last };
  }
  return { base: name.toLowerCase(), side: "m" };
}

/** What a mesh is: { kind: "muscle"|"bone"|"skin"|"hair"|"nail", group } or null to drop it. */
export function classify(base) {
  if (DROPPED.test(base) && !/^iliotibial_tract$/.test(base)) return null;
  if (BONE_RULE.test(base)) return { kind: "bone", group: "bone" };
  if (HAIR_RULE.test(base)) return { kind: "hair", group: base.startsWith("hairs_of_head") ? "hair" : "brow" };
  if (NAIL_RULE.test(base)) return { kind: "nail", group: "nail" };
  for (const [group, rule] of SKIN_RULES) if (rule.test(base)) return { kind: "skin", group };
  for (const [group, rule] of MUSCLE_RULES) if (rule.test(base)) return { kind: "muscle", group };
  return null;
}

/** Upper fibres (above the top of the shoulder blade) are traps; middle and lower are upper back. */
export function trapeziusGroup(centroidY, scapulaTopY) {
  return centroidY > scapulaTopY ? "traps" : "upperback";
}
