# Ивритский справочник производства и отделки

Версия `manufacturing_he_v1`. 575 понятий, 1479 вариантов написания.
Авторитетный источник: [JSON](../data/manufacturing_he_v1.json). Этот документ генерируется командой
`python tools/render_manufacturing_reference.py`, правки терминов вносятся в JSON.
SHA256 источника: `10dce1d88b8387c93df0391a077b595b2285a6b2ee4017b35dae6ff05e803fb0`.

Это курируемая начальная база, без независимой отраслевой приёмки каждого термина.
Справочник помогает читать документы. Он не является закрытым списком допустимых слов,
каталогом SKU, таблицей цен или основанием для автоматического выбора материала.
Неизвестные слова, исходная цитата, координаты, единицы и область действия сохраняются.

Смысл зависит от контекста: פשתן внутри шкафа обычно обозначает декор; בד פשתן
в обивке означает ткань. מלמין не определяет основу панели, אקרילי может означать
покрытие или материал. Порода и древесный рисунок не доказывают массив.
שיש бывает общим названием столешницы. Бренд и שווה ערך не определяют точный SKU.
בכל и ללא меняют количество/область действия и исключения, их нельзя терять.

## Материалы и основы

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| לביד, לבידים, דיקט, סנדוויץ', סנדויץ', לוח לבוד | plywood | `material.plywood` |
| לביד ימי, דיקט ימי, סנדוויץ' ימי | marine plywood | `material.marine_plywood` |
| לביד ליבנה, סנדוויץ' ליבנה, בירץ' | birch plywood | `material.birch_plywood` |
| לביד צפצפה, סנדוויץ' צפצפה | poplar plywood | `material.poplar_plywood` |
| לביד אוקומה, סנדוויץ' אוקומה | okoume plywood | `material.okoume_plywood` |
| לביד גמיש, דיקט גמיש | flexible plywood | `material.flexible_plywood` |
| לביד מצופה פילם, דיקט טגו, טגו | film faced plywood | `material.film_faced_plywood` |
| סיבית, שבבית, לוח סיבית, לוחות סיבית | particleboard | `material.particleboard` |
| סיבית מצופה מלמין, סיבית מלמין, MFC, LDSP, ЛДСП | melamine faced particleboard | `material.mfc` |
| MDF, מ.ד.פ, אמ די אף, מדיום | medium density fibreboard | `material.mdf` |
| HDF, היי דנסיטי | high density fibreboard | `material.hdf` |
| MDF ירוק, מדיום ירוק, MDF עמיד לחות | moisture resistant MDF | `material.moisture_resistant_mdf` |
| MDF אדום, מדיום מעכב בעירה | fire retardant MDF | `material.fire_retardant_mdf` |
| OSB, או אס בי | oriented strand board | `material.osb` |
| מזונית, לוח מזונית | hardboard | `material.hardboard` |
| לוח נגרים, בלוקבורד | blockboard | `material.blockboard` |
| עץ מלא, עץ גושני | solid wood | `material.solid_wood` |
| בוצ'ר, בוצ׳ר, בוצר, בוצ'ר בלוק, butcher block | edge glued timber panel | `material.butcher_block` |
| עץ רב שכבתי, קורות מודבקות, עץ מודבק | glued laminated timber | `material.glulam` |
| CLT, עץ מוצלב | cross laminated timber | `material.clt` |
| במבוק, לוח במבוק | bamboo | `material.bamboo` |
| שעם, לוח שעם | cork | `material.cork` |
| פורניר, פורניר טבעי, שכבת פורניר | wood veneer | `material.veneer` |
| פורניר משוחזר, פורניר הנדסי | reconstituted veneer | `material.reconstituted_veneer` |
| פורמייקה, HPL, פורמיקה | high pressure laminate | `material.hpl` |
| קומפקט, טרספה, קומפקט למינציה | compact laminate | `material.compact_hpl` |
| מלמין, ציפוי מלמין | melamine facing | `material.melamine` |
| PVC, פי וי סי, לוח פי וי סי | PVC sheet | `material.pvc_sheet` |
| PET, ציפוי פט | PET facing | `material.pet_facing` |
| ציפוי אקרילי, חזית אקרילית, אקרילי לחזיתות | acrylic furniture facing | `material.acrylic_facing` |
| פרספקס, אקריליק, פלקסיגלס, PMMA | acrylic sheet | `material.acrylic_sheet` |
| פוליקרבונט, לקסן | polycarbonate | `material.polycarbonate` |
| פוליאתילן, PE, HDPE | polyethylene | `material.polyethylene` |
| פוליפרופילן, PP | polypropylene | `material.polypropylene` |
| ABS, איי בי אס | ABS plastic | `material.abs` |
| פוליסטירן, PS | polystyrene | `material.polystyrene` |
| פי וי סי מוקצף, פורקס | foamed PVC | `material.foam_pvc` |
| קאפה, לוח קאפה | foam board | `material.foam_board` |
| גבס, לוח גבס, לוחות גבס | gypsum board | `material.gypsum_board` |
| לוח צמנט, צמנטבורד, אקווה פאנל | cement board | `material.cement_board` |
| סידן סיליקט, לוח סיליקט | calcium silicate board | `material.calcium_silicate` |
| צמר סלעים, צמר מינרלי | mineral wool | `material.mineral_wool` |
| צמר זכוכית | glass wool | `material.glass_wool` |
| XPS, פוליסטירן מוקצף משוחל | extruded polystyrene insulation | `material.xps` |
| פלדה, פלדת פחמן | carbon steel | `material.steel` |
| ברזל, פלדה רכה | mild steel | `material.mild_steel` |
| פלדה מגולוונת, פח מגולוון, ברזל מגולוון | galvanized steel | `material.galvanized_steel` |
| נירוסטה, פלבם, פלב״ם, פלבמ | stainless steel | `material.stainless_steel` |
| אלומיניום, אלומיניום טבעי | aluminium | `material.aluminium` |
| פליז | brass | `material.brass` |
| נחושת | copper | `material.copper` |
| ברונזה, ארד | bronze | `material.bronze` |
| ברזל יצוק | cast iron | `material.cast_iron` |
| רשת אקספנדד, פח מרוג, אקספנדד | expanded metal | `material.expanded_metal` |
| פח מחורר, לוח מחורר | perforated sheet | `material.perforated_sheet` |
| זכוכית, זכוכיות | glass | `material.glass` |
| זכוכית מחוסמת, חיסום זכוכית | tempered glass | `material.tempered_glass` |
| זכוכית רבודה, טריפלקס | laminated glass | `material.laminated_glass` |
| זכוכית אקסטרה קליר, זכוכית דלת ברזל, אקסטרה קליר | low iron glass | `material.low_iron_glass` |
| זכוכית חלבית, זכוכית מותזת חול | frosted glass | `material.frosted_glass` |
| זכוכית פסים, זכוכית סבתא, זכוכית מחורצת | textured glass | `material.reeded_glass` |
| מראה, מראות, זכוכית מראה | mirror | `material.mirror` |
| מראה ברונזה | bronze mirror | `material.bronze_mirror` |
| מראה אפורה, מראה מעושנת | grey mirror | `material.grey_mirror` |
| זכוכית בידודית | insulated glazing | `material.insulated_glass` |
| אבן טבעית, לוח אבן | natural stone | `material.natural_stone` |
| שיש, מרמר | marble or generic worktop term | `material.marble` |
| גרניט | granite | `material.granite` |
| אבן גיר | limestone | `material.limestone` |
| טרוורטין, טרברטין | travertine | `material.travertine` |
| בזלת | basalt | `material.basalt` |
| קוורץ, משטח קוורץ, אבן קיסר | engineered quartz surface | `material.quartz_surface` |
| גרניט פורצלן, לוח פורצלן, פורצלן | porcelain slab | `material.porcelain_slab` |
| אבן סינטטית, אבן מסונטרת, דקטון | sintered surface | `material.sintered_stone` |
| קוריאן, משטח אקרילי, סוליד סרפס, משטח סוליד סרפייס | solid surface | `material.solid_surface` |
| טרצו, טראצו | terrazzo | `material.terrazzo` |
| בטון, בטון אדריכלי | concrete | `material.concrete` |
| מיקרוצמנט, מיקרוטופינג | microcement | `material.microcement` |
| קרמיקה, אריח קרמיקה | ceramic tile | `material.ceramic_tile` |
| בד, בדים, בד ריפוד | upholstery fabric | `material.fabric` |
| עור, עור טבעי | leather | `material.leather` |
| דמוי עור, סקאי | faux leather | `material.faux_leather` |
| לבד, בד לבד | felt | `material.felt` |
| קטיפה | velvet | `material.velvet` |
| בד פשתן, ריפוד פשתן | linen fabric | `material.linen_fabric` |
| ספוג, ספוג ריפוד, פוליאוריתן מוקצף | upholstery foam | `material.foam` |
| אקרילן, מילוי אקרילן | polyester batting | `material.batting` |
| גומי, יריעת גומי | rubber | `material.rubber` |
| סיליקון, סיליקון ניטרלי | silicone | `material.silicone` |
| אפוקסי, שרף אפוקסי | epoxy resin | `material.epoxy` |
| שרף פוליאסטר, פוליאסטר | polyester resin | `material.polyester_resin` |
| דבק נגרים, דבק לבן, PVA | PVA wood adhesive | `material.pva_glue` |
| דבק פוליאוריתן, דבק PU | polyurethane adhesive | `material.pu_glue` |
| דבק מגע | contact adhesive | `material.contact_glue` |
| דבק חם, EVA | hot melt adhesive | `material.hot_melt` |
| דבק PUR, פיור | reactive hot melt adhesive | `material.pur_edge_glue` |
| דבק הרכבה, סופר שבע, MS פולימר | construction adhesive | `material.construction_adhesive` |
| EPS, קלקר, פוליסטירן מוקצף | expanded polystyrene insulation | `material.eps` |
| משטח פורצלן, גרניט פורצלן, משטח קרמי | sintered / ceramic surface | `material.sintered_surface` |
| חיפוי מתכת, חיפוי נירוסטה, ציפוי מתכת | metal cladding | `material.metal_cladding` |

## Породы древесины

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| אלון, אלון אירופאי, אלון אמריקאי | oak | `species.oak` |
| מילה, עץ מילה | ash | `species.ash` |
| בוק, אשור | beech | `species.beech` |
| ליבנה, בירץ' | birch | `species.birch` |
| אגוז, אגוז אמריקאי | walnut | `species.walnut` |
| אורן, אורן פיני | pine | `species.pine` |
| אשוח | spruce | `species.spruce` |
| מייפל, אדר | maple | `species.maple` |
| דובדבן, עץ דובדבן | cherry | `species.cherry` |
| צפצפה | poplar | `species.poplar` |
| טיק, עץ טיק | teak | `species.teak` |
| אירוקו | iroko | `species.iroko` |
| ספלי, סאפלי | sapele | `species.sapele` |
| מהגוני | mahogany | `species.mahogany` |
| ארז, עץ ארז | cedar | `species.cedar` |
| אקליפטוס | eucalyptus | `species.eucalyptus` |
| לארץ', לגש | larch | `species.larch` |

## Покрытия, отделка и декор

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| צבע, צביעה | paint | `finish.paint` |
| יסוד, צבע יסוד, פריימר | primer | `finish.primer` |
| סילר, סנדינג סילר | sealer | `finish.sealer` |
| לכה, לקה | clear lacquer | `finish.lacquer` |
| לכה פוליאוריתנית, לכה פוליאוריתן | polyurethane lacquer | `finish.pu_lacquer` |
| על בסיס מים, בסיס מים, ע״ב מים, עב מים | waterborne coating | `finish.waterborne` |
| על בסיס ממס, בסיס ממס | solventborne coating | `finish.solventborne` |
| בייץ, ביץ, גיוון עץ | wood stain | `finish.wood_stain` |
| שמן לעץ, שמן דק, שימון | wood oil | `finish.wood_oil` |
| שעווה, ווקס | wax finish | `finish.wax` |
| צבע אטום, צביעה אטומה | opaque paint | `finish.opaque_paint` |
| צבע בתנור, צביעה בתנור | oven cured finish, process to verify | `finish.oven_paint` |
| צביעה באבקה, צבע אבקתי | powder coating | `finish.powder_coat` |
| אילגון, אנודייז, אנודיזציה | anodizing | `finish.anodize` |
| גלוון, גלוון חם | galvanizing | `finish.galvanize` |
| ציפוי כרום, כרום | chrome plating | `finish.chrome_plate` |
| ציפוי ניקל, ניקל | nickel plating | `finish.nickel_plate` |
| התזת חול, ניקוי חול | sandblasting | `finish.sandblast` |
| מוברש, גמר מוברש | brushed finish | `finish.brushed` |
| מלוטש, פוליש | polished finish | `finish.polished` |
| מט, מאט, גמר מט | matte | `finish.matte` |
| סופר מט, אולטרה מט | super matte | `finish.super_matte` |
| משי, סאטן, חצי מט | satin | `finish.satin` |
| חצי מבריק | semi gloss | `finish.semi_gloss` |
| מבריק, מבריק גבוה, היי גלוס | high gloss | `finish.high_gloss` |
| מחוספס, טקסטורה, מרקם | textured | `finish.textured` |
| חלק, משטח חלק | smooth | `finish.smooth` |
| דמוי עץ, טקסטורת עץ, מראה עץ | woodgrain decor | `finish.woodgrain` |
| פשתן, דמוי פשתן, טקסטורת פשתן | linen decor in cabinet interior | `finish.linen_decor` |
| נגד טביעות אצבע, אנטי פינגרפרינט | anti fingerprint | `finish.anti_fingerprint` |
| מעכב בעירה, עמיד אש | fire performance requires declared grade | `finish.fire_retardant` |
| עמיד למים, עמיד לחות | water or moisture resistance, not equivalent grades | `finish.water_resistant` |
| קנט, קנטים, פס קנט, פסי קנטים | edge band | `finish.edge_band` |
| קנט PVC, קנט פי וי סי | PVC edge band | `finish.pvc_edge` |
| קנט ABS | ABS edge band | `finish.abs_edge` |
| קנט עץ, קנט עץ מלא | solid timber edge | `finish.wood_edge` |
| קנט פורניר | veneer edge | `finish.veneer_edge` |
| פוסטפורמינג | postforming | `finish.postforming` |
| חד צדדי, צד אחד | one sided | `finish.one_sided` |
| דו צדדי, שני צדדים | two sided | `finish.two_sided` |

## Детали

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| גוף הארון, גופי הארונות, גוף, קרקס | cabinet carcass | `part.carcass` |
| דופן, דפנות, דופן ארון | cabinet side | `part.carcass_side` |
| גב הארון, גב ארון, גב, גבים | cabinet back | `part.backing` |
| תקרת הארון, גג הארון | cabinet top | `part.carcass_top` |
| תחתית הארון, רצפת הארון | cabinet bottom | `part.carcass_bottom` |
| מחיצה, מחיצות, חלוקה אנכית | vertical divider | `part.divider` |
| מדף, מדפים, מדפים פנימיים | shelf | `part.shelf` |
| מדף קבוע, מדפים קבועים | fixed shelf | `part.fixed_shelf` |
| מדף מתכוונן, מדפים מתכווננים | adjustable shelf | `part.adjustable_shelf` |
| מדף נשלף, מדפים נשלפים, sliding shelf, pullout shelf | pull out shelf | `part.pullout_shelf` |
| חזית, חזיתות, פרונט, פרונטים | front panel | `part.front` |
| דלת, דלתות, כנף, כנפיים | door leaf | `part.door` |
| מגירה, מגירות, מגרה, מגרות | drawer | `part.drawer` |
| חזית מגירה, חזיתות מגירות | drawer front | `part.drawer_front` |
| תחתית מגירה, תחתיות מגירות | drawer bottom | `part.drawer_bottom` |
| קלפה, קלפות | lift up front | `part.lift_front` |
| משטח עבודה, פלטה עליונה, הפלטה העליונה, שיש עליון | worktop | `part.worktop` |
| פלטת שולחן, משטח שולחן | tabletop | `part.tabletop` |
| סוקל, צוקל, מסד, פנל תחתון | plinth | `part.plinth` |
| פס מילוי, פילר, סרגל השלמה, מילואה | filler panel | `part.filler` |
| סגירה, סגירות, חיפוי צד | closure panel | `part.closure` |
| חיפוי, חיפויים, חיפוי קיר | cladding | `part.cladding` |
| מסגרת, מסגרות | frame | `part.frame` |
| קושרת, קושרות, קורת חיבור | rail or stretcher | `part.rail` |
| סרגל, סרגלים, רפפה, רפפות | slat | `part.slat` |
| רגל, רגליים, רגליות | leg | `part.leg` |
| בסיס, בסיסים | base | `part.base` |
| מושב, מושבים | seat | `part.seat` |
| משענת יד, ידית כיסא | armrest | `part.armrest` |
| משענת גב | backrest | `part.backrest` |
| כרית, כריות | cushion | `part.cushion` |
| הגבהה אחורית, פס הגבהה, סף אחורי | worktop upstand | `part.worktop_upstand` |
| רגל ממשטח, דופן ממשטח, דופן יורדת, מפל צדדי | vertical worktop return | `part.worktop_return` |
| מדף בין ארונות, מדף בין יחידות, מדפים בין ארונות | open shelf between blocks | `part.inter_block_shelf` |
| מדף חלול, מדף קופסה, מדף מעובה | hollow / built-up shelf | `part.hollow_shelf` |

## Изделия и сборки

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| ארון, ארונות | cabinet | `assembly.cabinet` |
| ארון תחתון, ארונות תחתונים | base cabinet | `assembly.base_cabinet` |
| ארון עליון, ארונות עליונים | wall cabinet | `assembly.wall_cabinet` |
| ארון גבוה, ארונות גבוהים | tall cabinet | `assembly.tall_cabinet` |
| ארון בגדים | wardrobe | `assembly.wardrobe` |
| ארון אמבטיה, ארון כיור | vanity | `assembly.vanity` |
| מטבח, מטבחים | kitchen | `assembly.kitchen` |
| אי, אי מטבח | kitchen island | `assembly.island` |
| דלפק, דלפקים | counter | `assembly.counter` |
| דלפק קבלה, עמדת קבלה | reception desk | `assembly.reception` |
| ויטרינה, ארון תצוגה | display cabinet | `assembly.display_cabinet` |
| ספריה, ספרייה, כוורת | bookcase | `assembly.bookcase` |
| שולחן, שולחנות | table | `assembly.table` |
| שולחן עבודה, מכתבה | desk | `assembly.desk` |
| ספסל, ספסלים | bench | `assembly.bench` |
| ספה, ספות | sofa | `assembly.sofa` |
| כיסא, כסא, כיסאות, כסאות | chair | `assembly.chair` |
| מחיצת חלל, מחיצה דקורטיבית | room partition | `assembly.partition` |
| מכלול דלת, משקוף ודלת | door set | `assembly.door_set` |

## Фурнитура и электрические компоненты

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| ציר, צירים | hinge | `hardware.hinge` |
| ציר סמוי, צירים סמויים | concealed hinge | `hardware.concealed_hinge` |
| ציר פסנתר | piano hinge | `hardware.piano_hinge` |
| טריקה שקטה, סגירה שקטה, בולם | soft close | `hardware.soft_close` |
| פתיחה בלחיצה, טיפ און, טיפ-און, TIP ON | push to open | `hardware.push_open` |
| מסילה, מסילות, מסילת מגירה | drawer slide | `hardware.slide` |
| שליפה מלאה, שליפה כפולה | full extension slide | `hardware.full_extension` |
| שליפה חלקית, שליפה אחת | partial extension slide | `hardware.partial_extension` |
| מסילה נסתרת, מסילות נסתרות | undermount drawer slide | `hardware.undermount_slide` |
| מסילה טלסקופית, מסילות כדוריות | telescopic slide | `hardware.telescopic_slide` |
| מערכת מגירות, דופן מגירה מתכת | drawer system | `hardware.drawer_system` |
| מנגנון קלפה, מנגנון הרמה | lift mechanism | `hardware.lift_mechanism` |
| בוכנת גז, בוכנה, בוכנות | gas strut | `hardware.gas_strut` |
| ידית, ידיות | handle | `hardware.handle` |
| ידית רוכבת, ידית קנט | edge mounted handle | `hardware.edge_handle` |
| ידית שקועה, ידית חרוטה | recessed handle | `hardware.recessed_handle` |
| ידית פרופיל, פרופיל גולה, גולה | handle profile | `hardware.profile_handle` |
| כפתור, ידית כפתור | knob | `hardware.knob` |
| תומך מדף, תומכי מדף, פין מדף | shelf support | `hardware.shelf_support` |
| רגלית מתכווננת, רגל מתכווננת | adjustable foot | `hardware.adjustable_foot` |
| תליה לארון, מתלה ארון | cabinet hanger | `hardware.cabinet_hanger` |
| זווית תליה, קונזולה, זוויתן | wall bracket | `hardware.wall_bracket` |
| מחבר, מחברים, פרזול חיבור | connector | `hardware.connector` |
| מחבר אקסצנטרי, מיניפיקס | cam connector | `hardware.cam_connector` |
| דיבל עץ, דיבלים, דיבל | dowel or wall plug, context required | `hardware.dowel` |
| למלו, ביסקוויט | biscuit joint insert | `hardware.biscuit` |
| בורג, ברגים | screw | `hardware.screw` |
| בורג עץ, ברגי עץ | wood screw | `hardware.wood_screw` |
| בורג קודח, ברגי פח | self tapping screw | `hardware.self_tapping_screw` |
| בורג מכונה, בורג מטרי | bolt | `hardware.bolt` |
| אום, אומים | nut | `hardware.nut` |
| שייבה, דיסקית, דסקית | washer | `hardware.washer` |
| מסמר, מסמרים | nail | `hardware.nail` |
| סיכה, סיכות, סיכות ריפוד | staple | `hardware.staple` |
| עוגן, עוגנים, ג'מבו | anchor | `hardware.anchor` |
| מנעול, מנעולים | lock | `hardware.lock` |
| תפס, לשונית, סגר | latch | `hardware.latch` |
| מגנט לדלת, סגר מגנטי | magnetic catch | `hardware.magnetic_catch` |
| גלגל, גלגלים, גלגלי ריהוט | caster | `hardware.caster` |
| אטם, אטמים, פס אטימה | gasket | `hardware.gasket` |
| מברשת אטימה, פס מברשת | brush seal | `hardware.seal_brush` |
| מעבר כבלים, רוזטה לכבלים, פתח כבלים, מכסה מעבר כבלים | cable grommet | `hardware.cable_grommet` |
| גריל אוורור, רשת אוורור, רשת איוורור, סבכת אוורור, פתח אוורור, פתחי אוורור | ventilation grille | `hardware.vent_grille` |
| פס לד, סרט לד | LED strip | `hardware.led_strip` |
| פרופיל תאורה, פרופיל לד | LED profile | `hardware.led_profile` |
| דיפיוזר, כיסוי חלבי לפרופיל | diffuser | `hardware.diffuser` |
| דרייבר, ספק כוח, שנאי לד | LED driver | `hardware.led_driver` |
| מפסק, מתג | switch | `hardware.switch` |
| חיישן, סנסור | sensor | `hardware.sensor` |
| שקע, שקעים | socket | `hardware.socket` |

## Производственные операции

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| חיתוך, ניסור, חתוך | cutting | `operation.cut` |
| ניסור לאורך, חיתוך לאורך | rip cutting | `operation.rip_cut` |
| ניסור לרוחב, חיתוך לרוחב | cross cutting | `operation.cross_cut` |
| גרונג, חיתוך בזווית, גירונג | mitre cutting | `operation.mitre` |
| פאזה, שיפוע, קטימת פינה | bevel | `operation.bevel` |
| CNC, סי אן סי, עיבוד ממוחשב | CNC machining | `operation.cnc` |
| כרסום, כרסום צורני | routing | `operation.routing` |
| חריץ, חריצים, חריצה, מגרעת לתאורה | groove | `operation.groove` |
| מגרעת, מדרגה, רבט | rebate | `operation.rebate` |
| קידוח, קדח, קדחים, קידוחים | drilling | `operation.drill` |
| קידוח כוס, קדח כוס, קידוח לציר | hinge cup boring | `operation.boring` |
| שיקוע, שקע לבורג | countersinking | `operation.countersink` |
| הברזה, תבריג | threading | `operation.thread` |
| הדבקת קנטים, קנטינג | edge banding | `operation.edge_banding` |
| הדבקת פורמייקה, הדבקת ציפוי | laminating | `operation.laminate` |
| הדבקת פורניר, כבישת פורניר | veneer pressing | `operation.veneer_press` |
| הדבקה, הדבקות | gluing | `operation.glue_up` |
| הקצעה, הקצעת עץ | planing | `operation.planing` |
| הקצעת עובי, כיול עובי | thicknessing | `operation.thicknessing` |
| שיוף, ליטוש, נייר לטש | sanding | `operation.sanding` |
| הברקה, מירוק | polishing | `operation.polishing` |
| התזה, צביעה בהתזה | spraying | `operation.spraying` |
| צביעה במברשת | brush coating | `operation.brushing` |
| צביעה ברולר | roller coating | `operation.rolling` |
| ייבוש, זמן ייבוש | drying | `operation.drying` |
| הקשיה, אשפרה | curing | `operation.curing` |
| כיפוף, כיפוף פח | bending | `operation.bending` |
| ערגול | rolling metal | `operation.rolling_metal` |
| ריתוך, ריתוכים | welding | `operation.welding` |
| ריתוך ארגון, TIG | TIG welding | `operation.tig` |
| ריתוך מיג, MIG, MAG | MIG MAG welding | `operation.mig` |
| הלחמה קשה | brazing | `operation.brazing` |
| הלחמה | soldering | `operation.soldering` |
| חיתוך לייזר, לייזר | laser cutting | `operation.laser_cut` |
| חיתוך מים, ווטר ג'ט | waterjet cutting | `operation.waterjet` |
| חיתוך פלזמה | plasma cutting | `operation.plasma` |
| ניקוב, ניקובים | punching | `operation.punch` |
| השחזה, השחזת ריתוכים | grinding | `operation.grinding` |
| הרכבה, הרכבות | assembly | `operation.assembly` |
| התקנה, התקנות, הרכבה באתר | installation | `operation.installation` |
| פירוק, פירוקים | disassembly | `operation.disassembly` |
| הובלה, משלוח, שינוע | transport | `operation.transport` |
| אריזה, אריזות | packing | `operation.packing` |
| לקיחת שבלונה, תבנית, שבלונה | templating | `operation.templating` |
| מדידה, מדידות, מדידת שטח, מידות בשטח, למדוד בשטח, מדידה בשטח, לפי מדידה, לפי מידות בשטח | site measurement | `operation.measurement` |
| ריפוד, עבודת רפד | upholstery | `operation.upholstery` |
| תפירה, תפירות | sewing | `operation.sewing` |
| קפיטונאז', כפתור ריפוד | tufting | `operation.tufting` |
| בוקמאץ', התאמת פורניר, התאמת סיבים | veneer matching | `operation.bookmatch` |
| כיוון סיבים, כיוון הפורניר | grain direction | `operation.grain_direction` |
| פינה מעוגלת, עיגול פינות, רדיוס פינה | rounded corner | `operation.round_corner` |
| פתח, פתחים, חיתוך לכיור, חור לכיור | cutout | `operation.cutout` |
| חיבור, חיבורים | joint | `operation.joint` |
| סין וגרז, סין וגרזים | mortise and tenon | `operation.mortise_tenon` |
| זנב סנונית | dovetail joint | `operation.dovetail` |
| חיבור אצבעות, פינגר ג'וינט | finger joint | `operation.finger_joint` |
| תפר ריתוך, ריתוך רציף | weld seam | `operation.weld_seam` |
| חריץ לכבל, תעלה לכבל, תעלת חיווט, חריץ לחיווט | cable groove / channel | `operation.cable_groove` |
| חריץ לתאורה, חריץ עבור גוף, חריץ לפרופיל, מגרעת לפרופיל | lighting groove | `operation.lighting_groove` |
| פתח לכיור, חיתוך לכיור, חור לכיור | sink cutout | `operation.sink_cutout` |
| פתח לכיריים, חיתוך לכיריים, פתח לכירים | hob cutout | `operation.hob_cutout` |
| חור לברז, קדח לברז, קידוח לברז | tap hole | `operation.tap_hole` |
| מגרעת להתקנה שטוחה, חריטה לקו אפס, מדרגה לכיור | flush-mount rebate | `operation.flush_rebate` |
| עיבוי קנט, קנט מעובה, עיבוי שפה | edge thickening | `operation.edge_thickening` |

## Размеры, единицы и количество

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| רוחב, רחב | width | `dimension.width` |
| גובה, גבהים | height | `dimension.height` |
| עומק | depth | `dimension.depth` |
| אורך, אורכים | length | `dimension.length` |
| עובי, עוביים | thickness | `dimension.thickness` |
| קוטר, קטרים, Ø, ⌀ | diameter | `dimension.diameter` |
| רדיוס, R | radius | `dimension.radius` |
| מרווח, מרווחים, מרחק | spacing | `dimension.spacing` |
| מידת פנים, מידה פנימית, נטו | clear internal dimension | `dimension.clearance` |
| מידה כללית, מידות חוץ, ברוטו | overall dimension | `dimension.overall` |
| מפלס, גובה מפני ריצוף, אפס אפס | level | `dimension.level` |
| קנה מידה, קנ״מ, קנמ | drawing scale | `dimension.scale` |
| מ״מ, מ"מ, ממ, mm | millimetre | `dimension.millimetre` |
| ס״מ, ס"מ, סמ, cm | centimetre | `dimension.centimetre` |
| מטר, מטרים, מ', m | metre | `dimension.metre` |
| מ״ר, מ"ר, מטר רבוע, m2, m² | square metre | `dimension.square_metre` |
| מ״ק, מ"ק, מטר מעוקב, m3, m³ | cubic metre | `dimension.cubic_metre` |
| מטר רץ, מ"א, מ״א, מטר אורך | linear metre | `dimension.linear_metre` |
| יחידה, יחידות, יח', יח׳, יח | piece | `dimension.piece` |
| זוג, זוגות | pair | `dimension.pair` |
| סט, סטים, מערכת | set | `dimension.set` |
| לוח, לוחות, פלטה, פלטות | sheet | `dimension.sheet` |
| ק״ג, ק"ג, קג, kg | kilogram | `dimension.kilogram` |
| ליטר, ל', L | litre | `dimension.litre` |
| אחוז, אחוזים, % | percent | `dimension.percent` |
| מעלה, מעלות, ° | degree | `dimension.degree` |

## Область действия, условия и исключения

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| כל, בכל, בכל אחד, לכל, כולם | all or each, preserve scope | `qualifier.all` |
| בכל ארון, בתוך כל הארונות, לכל ארון | per cabinet | `qualifier.per_cabinet` |
| זהה, זהים, שווה, שווים, בגבהים זהים | equal | `qualifier.equal` |
| למעט, מלבד, פרט ל, חוץ מ | except | `qualifier.except` |
| ללא, בלי, לא כולל | without | `qualifier.without` |
| כולל, כלול, לרבות | including | `qualifier.including` |
| שווה ערך, ש״ע, ש"ע, שו״ע, או שווה ערך | or equivalent, not exact brand | `qualifier.equivalent` |
| מאושר, באישור, לאישור | approval qualifier | `qualifier.approved` |
| על ידי אחרים, ע״י אחרים, באחריות המזמין, לא לביצוע | by others | `qualifier.by_others` |
| קיים, קיימת, קיימים | existing | `qualifier.existing` |
| חדש, חדשה, חדשים | new | `qualifier.new` |
| אופציונלי, אופציה, חלופה | optional or alternative | `qualifier.optional` |
| בקירוב, בערך, כ, כ- | approximate | `qualifier.approximately` |
| מינימום, לפחות, מזערי | minimum | `qualifier.minimum` |
| מקסימום, לכל היותר, מירבי | maximum | `qualifier.maximum` |
| פנים, פנימי, פנימית, בתוך | interior | `qualifier.inside` |
| חוץ, חיצוני, חיצונית | exterior | `qualifier.outside` |
| גלוי, חשוף, נראה | visible | `qualifier.visible` |
| סמוי, נסתר, נסתרת | concealed | `qualifier.concealed` |
| קבוע, קבועה | fixed | `qualifier.fixed` |
| מתכוונן, מתכווננת | adjustable | `qualifier.adjustable` |
| נשלף, נשלפת, ניתן לפירוק | removable | `qualifier.removable` |
| ימין, ימני, ימנית | right | `qualifier.right` |
| שמאל, שמאלי, שמאלית | left | `qualifier.left` |
| עליון, עליונה, למעלה | upper | `qualifier.top` |
| תחתון, תחתונה, למטה | lower | `qualifier.bottom` |
| קדמי, קדמית | front | `qualifier.front` |
| אחורי, אחורית | rear | `qualifier.rear` |
| לא מוצג, לא משורטט, לא מסומן | not shown | `qualifier.not_shown` |
| למדוד באתר, לפי מדידה, לוודא בשטח | verify on site | `qualifier.verify_site` |
| לפי פרט, ראה פרט, ע״פ פרט | according to detail | `qualifier.according_detail` |
| לפי תכנית, לפי תוכנית, עפ״י תכנית | according to plan | `qualifier.according_plan` |
| טיפוסי, חוזר, פרט טיפוסי | typical repeated detail | `qualifier.typical` |
| מידות לא מצוינות, יחידות לא מצוינות | units unspecified | `qualifier.unit_unknown` |
| דו צדדי, דו-צדדי, משני הצדדים, שני צדדים | both sides / two-sided | `qualifier.both_sides` |
| חד צדדי, חד-צדדי, צד אחד | single side | `qualifier.single_side` |

## Чертежи и документы

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| תכנית, תוכנית, מבט על | plan view | `document.plan` |
| חזית, מבט חזית | elevation view | `document.elevation` |
| מבט חוץ, מבט חיצוני, outside view | exterior view | `document.exterior_view` |
| מבט פנים, מבט פנימי, inside view | interior view | `document.interior_view` |
| חתך, חתכים, חתך א א | section | `document.section` |
| פרט, פרטים, פרט חיבור, פרט ביצוע | detail | `document.detail` |
| איזומטריה, מבט איזומטרי, אקסונומטריה | isometric view | `document.isometric` |
| הדמיה, הדמיות | render | `document.render` |
| מפרט, מפרט טכני, הערות נגרות | specification | `document.specification` |
| רשימה, טבלה, רשימת נגרות | schedule | `document.schedule` |
| מהדורה, עדכון, רביזיה | revision | `document.revision` |
| לביצוע, תכנית לביצוע | for execution | `document.approved_execution` |
| לעיון, למכרז, לא לביצוע | drawing issue status | `document.drawing_only` |
| דוגמה, דוגמא, דוגמת חומר, דוגמית | material sample | `document.sample` |
| מניפת צבעים, דוגמת גוון, דוגמת צבע | colour / finish swatch | `document.swatch` |
| לאישור דוגמה, אישור דוגמא, דוגמה לאישור, לאישור המזמין | sample approval | `document.sample_approval` |
| לוודא מידות, בדיקת מידות, אימות מידות, יש לוודא באתר | verify dimensions | `document.verify_dimensions` |
| מצב קיים, מידות קיימות, תכנית עדות, תוכנית עדות | as-built condition | `document.as_built` |
| שבלונה, שבלונה בשטח, תבנית חיתוך | fabrication template | `document.template` |
| תכנית ייצור, תוכנית ייצור, שרטוט ייצור, תכניות עבודה, תוכניות עבודה | shop drawing | `document.shop_drawing` |
| מקרא, סימנים מוסכמים | drawing legend | `document.legend` |

## Бренды и названия серий

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| בלום, BLUM | Blum, not a hardware specification | `brand.blum` |
| הטיש, Hettich | Hettich | `brand.hettich` |
| גראס, Grass | Grass | `brand.grass` |
| בלורן, בלוראן, Bluran | Bluran | `brand.bluran` |
| אברבוך, Averbuch | Averbuch | `brand.averbuch` |
| אגר, Egger | Egger | `brand.egger` |
| קרונוספאן, קרונוספן, Kronospan | Kronospan | `brand.kronospan` |
| פינסה, Finsa | Finsa | `brand.finsa` |
| פורמייקה, Formica | Formica, also generic HPL usage | `brand.formica` |
| פונדרמקס, Fundermax | Fundermax | `brand.fundermax` |
| אבן קיסר, Caesarstone | Caesarstone | `brand.caesarstone` |
| קוריאן, Corian | Corian | `brand.corian` |
| דקטון, Dekton | Dekton | `brand.dekton` |
| פניקס, FENIX | FENIX | `brand.fenix` |
| טמבור, Tambour | Tambour | `brand.tambour` |
| נירלט, Nirlat | Nirlat | `brand.nirlat` |
| טנדם, TANDEM | Blum TANDEM product range | `brand.tandem` |
| מובנטו, MOVENTO | Blum MOVENTO product range | `brand.movento` |
| לגראבוקס, LEGRABOX | Blum LEGRABOX product range | `brand.legrabox` |
| אוונטוס, AVENTOS | Blum AVENTOS product range | `brand.aventos` |

## Цвета и системы обозначений

| Иврит, варианты | Английское понятие | ID |
|---|---|---|
| לבן, לבנה | white | `color.white` |
| לבן שבור, אוף וייט | off white | `color.off_white` |
| שמנת, קרם | cream | `color.cream` |
| שנהב | ivory | `color.ivory` |
| שחור, שחורה | black | `color.black` |
| אפור, אפורה | grey | `color.grey` |
| אפור בהיר | light grey | `color.light_grey` |
| אפור כהה | dark grey | `color.dark_grey` |
| אנתרציט | anthracite | `color.anthracite` |
| גרפיט | graphite | `color.graphite` |
| כסף, כסוף | silver | `color.silver` |
| זהב, זהוב | gold | `color.gold` |
| ברונזה | bronze colour | `color.bronze` |
| נחושת | copper colour | `color.copper` |
| בז', בז׳, בז | beige | `color.beige` |
| חול, גוון חול | sand | `color.sand` |
| טאופ, טופ | taupe | `color.taupe` |
| גרייז', גרייג' | greige | `color.greige` |
| חום, חומה | brown | `color.brown` |
| חום בהיר | light brown | `color.light_brown` |
| חום כהה | dark brown | `color.dark_brown` |
| שוקולד | chocolate | `color.chocolate` |
| קפה | coffee | `color.coffee` |
| קרמל | caramel | `color.caramel` |
| לוז | hazelnut | `color.hazelnut` |
| אדום, אדומה | red | `color.red` |
| בורדו | burgundy | `color.burgundy` |
| טרקוטה | terracotta | `color.terracotta` |
| כתום, כתומה | orange | `color.orange` |
| צהוב, צהובה | yellow | `color.yellow` |
| חרדל | mustard | `color.mustard` |
| ירוק, ירוקה | green | `color.green` |
| זית, ירוק זית | olive | `color.olive` |
| מרווה, ירוק מרווה | sage | `color.sage` |
| מנטה, ירוק מנטה | mint | `color.mint` |
| ירוק יער | forest green | `color.forest_green` |
| כחול, כחולה | blue | `color.blue` |
| תכלת, כחול בהיר | light blue | `color.light_blue` |
| כחול נייבי, כחול כהה | navy | `color.navy` |
| טורקיז | turquoise | `color.turquoise` |
| פטרול | petrol | `color.petrol` |
| סגול, סגולה | purple | `color.purple` |
| לילך | lilac | `color.lilac` |
| ורוד, ורודה | pink | `color.pink` |
| ורוד עתיק | blush | `color.blush` |
| שקוף, שקופה | transparent | `color.transparent` |
| שקוף למחצה | translucent | `color.translucent` |
| טבעי, טבעית | natural | `color.natural` |
| מולבן, מולבנת | bleached | `color.bleached` |
| מעושן, מעושנת | smoked | `color.smoked` |
| חלודה, חלוד | rust colour | `color.rust` |
| פנינה, פנינתי | pearl | `color.pearl` |
| מטאלי, מטלית | metallic | `color.metallic` |
| RAL, ראל | RAL code, preserve full digits | `color.ral` |
| NCS, אן סי אס | NCS code, preserve full identifier | `color.ncs` |

## Источники и проверка

База объединяет существующую таксономию Coasterly и курируемый отраслевой seed.
Для проверки словоупотребления использованы открытые материалы производителей:
[Lavi](https://www.lvl.co.il/), [Bluran](https://www.bluran.co.il/mirus/cached_content/nav.html),
[Tambour](https://tambour.co.il/מסמכים-טכניים/). Они не подтверждают автоматически каждый термин базы.
Новые значения модели не добавляются в справочник без отдельной проверки и изменения версии.
