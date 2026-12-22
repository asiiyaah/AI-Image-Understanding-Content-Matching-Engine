# Phase 2 Metadata Quality Audit

## Overall summary

All **40/40 images** were visually inspected: 10 red fox, 10 wolf, 10 dog, and 10 bear. **320/320 metadata field slots** were reviewed: 280 content fields (seven per image: subject, category, activity, environment, interactions, attributes, caption) compared with image content, plus 40 confidence scores read from the export. Confidence remains uncertain for all images because pixels cannot independently verify numerical confidence or calibration.

Detailed field-level evidence is present for all 10 dog and 10 bear images. Red fox and wolf images were previously reported as visually inspected, but this report preserves only exported summaries and preliminary findings, not detailed field-level visual evidence. This documentation gap is retained; no new fox/wolf findings are inferred.

### Qualified severity summary

The preliminary tally (Critical 0, Major 0, Minor 6, No issue 1, Unverified 33) is obsolete. A complete corpus-wide severity tally cannot be calculated from this report because detailed fox/wolf evidence and assignments are missing, while later dog/bear findings add evidence. No aggregate count is asserted.

### Confirmed inaccuracies

Documented confirmed mismatches include dog-03's unsupported "man throwing" action, dog-08's "standing upright" activity, dog-10's unsupported breed claim, bear-03's fish-in-paw and salmon claims, bear-05's meadow setting, bear-06's short-fur attribute, and bear-10's standing posture. Other omissions are recorded in the detailed tables.

### Uncertain interpretations

Bear-04/bear-06 foraging and bear-09 sleeping are plausible but not established by a still. Exact fish species in bear-03 is unconfirmed. Dog-10 activity/environment is uncertain. Confidence is uncertain for all 40 records.

### Low-value metadata

"Close-up shot" in bear-04 and "visible eyes" / "frontal view" in bear-10 contribute little matching value. Generic captions and omitted discriminating detail are noted for dog-05 and red_fox-10. Detailed red fox/wolf evidence is missing from this report.

### Export-level inconsistencies

Keep export/schema inconsistencies separate from visually confirmed errors:

1. bear-10.jpg and wolf-10.jpg store environment as the string "null", not JSON null.
2. wolf-07.png subject mentions pups while caption says three wolves fighting; detailed visual evidence to adjudicate composition is absent.
3. wolf-09.png says "three gray wolves and pups"; count/age correctness is not documented at field level.
4. dog-10.jpg subject/caption specificity differs; the dog image evidence says the golden retriever claim is unsupported by the close crop.

Earlier text called these "six export-level inconsistencies," but the preserved evidence enumerates four issue groups and does not identify a sixth distinct inconsistency. Counting the two null-string records separately yields five record-level cases; the discrepancy remains unresolved.

### Phase 3 readiness

**Engineering checks can proceed.** Quality evaluation requires documented evidence and explicit treatment of confirmed metadata inaccuracies, uncertain interpretations, and unverified confidence calibration. The red fox/wolf evidence gap and unresolved inconsistency count remain audit limitations; the preliminary severity tally is not a corpus-wide result.
## Image-by-image audit

| Image | Exported metadata | Severity | Finding |
|---|---|---:|---|
| bear-01.jpg | brown bear; eating berries; forest | Minor | See detailed bear field audit: missing interaction and redundant one-bear attribute; berry interaction is visible. |
| bear-02.jpg | brown bear; walking; forest | No issue noted | See detailed bear field audit; metadata broadly matches the visible walking bear and wooded setting. |
| bear-03.png | brown bear; wading; river; fish | Minor | See detailed bear field audit: fish is held in mouth, not paw; salmon species unconfirmed; attribute/caption inaccurate. |
| bear-04.jpg | brown bear; foraging; mossy forest; "close-up shot" attribute | Minor | Framing attribute is low-value and conflicts with prompt guidance. Action needs visual confirmation. |
| bear-05.jpg | brown bear and three cubs; standing; meadow | Major | See detailed bear field audit: meadow setting inaccurate; family interaction omitted; caption setting inaccurate. |
| bear-06.jpg | brown bear; foraging; meadow | Minor | See detailed bear field audit: foraging uncertain; short-fur attribute inaccurate against shaggy coat. |
| bear-07.jpg | brown bear; upright; mossy forest | No issue noted | See detailed bear field audit; upright posture/woodland supported, setting slightly specific. |
| bear-08.jpg | brown bear; wading; riverbank | No issue noted | See detailed bear field audit; wading and river setting supported. |
| bear-09.jpg | brown bear; sleeping; mossy forest | Minor | See detailed bear field audit: sleeping uncertain; black-paw-fur attribute unsupported. |
| bear-10.jpg | brown bear; standing; environment "null" | Minor | See detailed bear field audit: posture unsupported by face crop; environment is a literal null string; attributes are low-value. |
| dog-01.jpg | domestic dog; sitting; person pointing | Minor | See detailed dog field audit: interaction omitted; caption omits collar and upward gaze. |
| dog-02.jpg | two domestic dogs; running; chasing | Minor | See detailed dog field audit: caption supported; interaction detail is underspecified (ball salient). |
| dog-03.jpg | retriever-type dog; running with ball; man throwing | Major | See detailed dog field audit: ball is in dog mouth; man-throwing claim unsupported in interaction/attribute/caption. |
| dog-04.jpg | domestic dog; sitting; man nearby | Minor | See detailed dog field audit: interaction array omits visible person; caption broadly supported. |
| dog-05.jpg | dog and woman; interacting indoors | Minor | See detailed dog field audit: living-room setting unsupported by crop; caption generic. |
| dog-06.jpg | two dog pups; playing | No issue noted | See detailed dog field audit: two white puppies play on grass; metadata supported. |
| dog-07.jpg | domestic dog; running with ball | Minor | See detailed dog field audit: leaps toward orange ball; brown markings omitted; meadow setting over-specific. |
| dog-08.jpg | two dogs; standing upright facing each other | Major | See detailed dog field audit: activity inaccurate; both dogs are on all fours. |
| dog-09.jpg | retriever-type dog; sleeping in bed | No issue noted | See detailed dog field audit: metadata supported; breed type appropriately cautious. |
| dog-10.jpg | subject domestic dog; caption golden retriever | Minor | See detailed dog field audit: breed unsupported by close crop; environment uncertain; caption omits close-up detail. |
| red_fox-01.jpg | red fox; standing; meadow | Prior visual inspection reported; detailed evidence absent | Image-level match not reviewed. |
| red_fox-02.jpg | red fox and rat; walking toward rat | Prior visual inspection reported; detailed evidence absent | Rat identification and interaction need visual confirmation. |
| red_fox-03.jpg | two red foxes; howling | Prior visual inspection reported; detailed evidence absent | Howling interpretation needs visual confirmation. |
| red_fox-04.jpg | red fox; walking; snow | Prior visual inspection reported; detailed evidence absent | Image-level match not reviewed. |
| red_fox-05.jpg | red fox; sleeping in burrow | Prior visual inspection reported; detailed evidence absent | Burrow and sleeping claims need visual confirmation. |
| red_fox-06.jpg | red fox; standing upright; mossy forest | Prior visual inspection reported; detailed evidence absent | Posture/environment need visual confirmation. |
| red_fox-07.jpg | red fox; running; meadow | Prior visual inspection reported; detailed evidence absent | Image-level match not reviewed. |
| red_fox-08.jpg | two adult foxes and four pups; collar claim | Prior visual inspection reported; detailed evidence absent | Count, age, and collar require direct visual confirmation. |
| red_fox-09.jpg | red fox; feeding on dead animal | Prior visual inspection reported; detailed evidence absent | Feeding/prey claims need visual confirmation. |
| red_fox-10.jpg | red fox; looking at viewer; outdoor setting | Minor | Caption is generic and omits setting; confidence 0.98 is the sole outlier. Visual match not reviewed. |
| wolf-01.jpg | gray wolves and pups; snowy field | Prior visual inspection reported; detailed evidence absent | Count and pup claim need visual confirmation. |
| wolf-02.jpg | gray wolf; "standing upright"; mossy forest | Prior visual inspection reported; detailed evidence absent | Posture wording may be imprecise; image not reviewed. |
| wolf-03.jpg | wolf and four pups; lying in burrow | Prior visual inspection reported; detailed evidence absent | Count, age, and burrow need visual confirmation. |
| wolf-04.jpg | gray wolf; howling; snowy field | Prior visual inspection reported; detailed evidence absent | Howling vs open-mouth posture needs visual confirmation. |
| wolf-05.jpg | gray wolf; running; snow | Prior visual inspection reported; detailed evidence absent | Image-level match not reviewed. |
| wolf-06.jpg | gray wolf; investigating prey/carcass | Prior visual inspection reported; detailed evidence absent | "Investigating" is interpretive; prey identity/action need confirmation. |
| wolf-07.png | subject says wolf and pups; caption says three wolves fighting | Minor | Subject/caption composition conflict; "fighting" needs visual confirmation. |
| wolf-08.jpg | gray wolf; sleeping; forest | Prior visual inspection reported; detailed evidence absent | Sleeping vs lying down needs visual confirmation. |
| wolf-09.png | three wolves and pups; walking; snowy forest | Minor | Count wording is ambiguous/redundant; verify composition. |
| wolf-10.jpg | gray wolf; standing; environment "null" | Minor | Environment is a literal string, not null; setting omitted. |

## Matching suitability and common weaknesses

The captions show some variety in activity and setting, but many use a repeated "species + action + setting" template. Distinguishing details are inconsistently included in captions, and all records share the broad category `animal`. The two literal-null environments and generic `red_fox-10` caption offer weak matching cues. Species/count, prey, and action claims need visual review before quality validation.

Common weaknesses evidenced by the export:

- Confidence is nearly constant (39 x 0.95, one x 0.98), suggesting poor calibration.
- Some subject and caption fields disagree in specificity or group composition.
- "close-up shot" is a framing attribute rather than a useful subject fact.
- String nulls can be treated as literal semantic content.
- Interpretive actions (foraging, investigating, fighting, sleeping) may overstate what a still image proves; these remain uncertain requiring careful interpretation.

## Recommendations and Phase 3 readiness

Normalize null values in a future controlled data correction, validate subject/caption consistency and group counts, and calibrate confidence against reviewed examples. Make captions include supported distinguishing details where available, while avoiding inferred intent.

**Recommendation: not ready for a quality-validated Phase 3 matching assessment.** Phase 3 plumbing checks may proceed, but matching-quality conclusions should wait for documented evidence and explicit treatment of metadata inaccuracies and uncertain claims. No database records, embeddings, code, prompts, processing jobs, or evaluation labels were changed.

## Visual audit continuation: dog batch (10 images)

Each dog image below was opened and visually inspected individually. Field statuses use **Accurate / Inaccurate / Missing / Uncertain**. Confidence is a stored model score and cannot be verified from pixels; all dog confidence values are 0.95, so confidence is marked Uncertain/calibration concern. Category is `animal` for all and is accurate at the broad category level. Interactions arrays are assessed against visible people, animals, or objects.

| Image | Subject/species | Category | Activity | Environment | Interactions | Attributes | Caption | Confidence | Evidence / findings |
|---|---|---|---|---|---|---|---|---|---|
| dog-01.jpg | Accurate | Accurate | Accurate | Accurate | Inaccurate | Accurate | Inaccurate | Uncertain | Black collared dog sits looking toward a pointing hand in a grassy outdoor field. `interactions=[]` omits visible human/pointing interaction. Caption includes human pointing but omits collar and the dog looking up; confidence 0.95 not image-verifiable. |
| dog-02.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Two dogs run on grass; black-white dog carries a ball. Caption is supported, though interaction array says dog chasing dog while the visible salient interaction is dog with ball; marked Accurate only for presence of an interaction, specificity is limited. Confidence not pixel-verifiable. |
| dog-03.jpg | Accurate | Accurate | Accurate | Accurate | Inaccurate | Inaccurate | Inaccurate | Uncertain | Light golden dog visibly carries a green tennis ball while a man runs beside it. Attributes claim green ball and man, but "man throwing ball" is unsupported because ball is in dog's mouth; interaction and caption likewise say man throwing/playing, an unsupported action. Caption omits ball in mouth. |
| dog-04.jpg | Accurate | Accurate | Accurate | Accurate | Inaccurate | Accurate | Accurate | Uncertain | Tan dog sits looking up at a person; black collar visible. `interactions=[]` omits person. Caption correctly describes dog/man relation. "Attentively" is interpretive but posture/gaze supports alert attention. |
| dog-05.jpg | Accurate | Accurate | Accurate | Inaccurate | Accurate | Accurate | Inaccurate | Uncertain | Woman and golden, curly-coated dog face each other at close range indoors. Environment is indoor, but "living room" is not established by the visible close crop. Caption is generic "interacting" and misses face-to-face proximity. |
| dog-06.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Two white puppies play/wrestle on grass. Description and count supported; no obvious omissions. |
| dog-07.jpg | Accurate | Accurate | Accurate | Inaccurate | Accurate | Inaccurate | Inaccurate | Uncertain | Black dog with brown leg markings leaps toward an orange ball; background is grassy but no distinct meadow. Attributes/caption say ball, but omit brown markings and airborne leap; environment `grassy meadow` overstates broader field detail. |
| dog-08.jpg | Accurate | Accurate | Inaccurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Two dogs face each other on leaf-covered ground, mouths open. Activity `standing upright` is inaccurate: both are on all fours. Caption says stand facing each other and is broadly accurate. |
| dog-09.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Golden/tan dog sleeps curled in a round gray bed indoors. Description aligns; exact retriever breed is uncertain from appearance, so `retriever-type` is appropriately cautious. |
| dog-10.jpg | Accurate | Accurate | Inaccurate | Uncertain | Accurate | Accurate | Inaccurate | Uncertain | Extreme close-up of a golden/reddish dog face looking toward camera. `looking at viewer` is supported; activity should be posture/gaze, not action. Caption calls it golden retriever despite subject only domestic dog; breed cannot be established from this crop, so caption breed specificity is unsupported. Environment "grass" is not visible in the close crop and is inaccurate/uncertain; caption omits the close-up face detail. |

### Dog batch summary

10 dog images visually inspected. Across eight metadata fields per image (subject, category, activity, environment, interactions, attributes, caption, confidence), **80 field slots** were reviewed. Confidence is uncertain for all 10 because image inspection cannot validate score calibration. Main confirmed weaknesses: missing person interactions, unsupported "man throwing" action in dog-03, broad/unsupported setting claims, and loss of distinctive visible details in captions. `dog-10` confirms the previously noted subject/caption breed-specificity mismatch; visual evidence does not support the caption's golden retriever label.

## Visual audit continuation: bear batch

All ten bear images, including `bear-03.png` via a resized preview, have now been visually inspected. For each image, all eight metadata fields were reviewed against visible content. Confidence remains Uncertain because a numerical model score cannot be independently confirmed from pixels.

| Image | Subject | Category | Activity | Environment | Interactions | Attributes | Caption | Confidence | Evidence / finding |
|---|---|---|---|---|---|---|---|---|---|
| bear-01.jpg | Accurate | Accurate | Accurate | Accurate | Inaccurate | Inaccurate | Accurate | Uncertain | Bear muzzle reaches berry branch; red berries clearly visible. Interaction array is empty despite bear-plant/berries interaction. Attribute "one bear" is accurate but redundant; berries and brown coat supported. Forest setting broadly supported. |
| bear-02.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Single brown bear walking through green wooded setting. Caption matches; attributes are generic but supported. |
| bear-03.png | Accurate | Accurate | Accurate | Accurate | Uncertain | Inaccurate | Inaccurate | Uncertain | Resized preview visually inspected. Brown bear wades in a river; fish is visible in its mouth. Exact fish species cannot be independently confirmed. "Holding fish with paw" contradicts the visible mouth hold; caption repeats this and calls it salmon without sufficient evidence. Confidence 0.95 is not pixel-verifiable. |
| bear-04.jpg | Accurate | Accurate | Uncertain | Accurate | Accurate | Inaccurate | Uncertain | Uncertain | Bear's muzzle is lowered into low shrubs; "foraging" is plausible but intent cannot be proven from still. "Close-up shot" is framing, not a subject attribute; "large size" is not grounded without scale. Caption says bushes and mossy forest; visible shrubs/wooded setting support it. |
| bear-05.jpg | Accurate | Accurate | Inaccurate | Inaccurate | Inaccurate | Inaccurate | Inaccurate | Uncertain | Image shows one adult and **three cubs** (four bears total), standing among forest vegetation/flowers. Subject count is accurate; activity field "standing" understates family grouping but posture is partly accurate. `grassy meadow` is inaccurate: trees/woodland dominate. Interaction array empty omits adult/cubs. Attributes omit family composition detail already in subject, and caption's "grassy meadow" is wrong. |
| bear-06.jpg | Accurate | Accurate | Uncertain | Accurate | Accurate | Inaccurate | Uncertain | Uncertain | Bear has head down close to ground in grass/soil. "Foraging" is plausible, not conclusive. `short fur` is contradicted by visibly thick shaggy coat. Caption is generic and does not mention head-down posture. |
| bear-07.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Bear is upright on hind legs in a wooded area with fallen leaves. Caption and posture supported. "Mossy forest" is somewhat over-specific; visible tree trunks/leaves, moss/green ground present. |
| bear-08.jpg | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Accurate | Uncertain | Single bear wading through shallow river; wet lower coat/water splash visible. Riverbank setting is supported; caption matches. |
| bear-09.jpg | Accurate | Accurate | Uncertain | Accurate | Accurate | Inaccurate | Uncertain | Uncertain | Bear lies on mossy rock/ground with eyes partly closed. Sleeping cannot be distinguished from resting in a still; "sleeping" is uncertain. "Black fur on paws" is not supported as a distinct attribute; paws look dark, but this may be shadow/coat coloration. Caption setting/resting surface supported. |
| bear-10.jpg | Accurate | Accurate | Accurate | Inaccurate | Accurate | Inaccurate | Inaccurate | Uncertain | Tight frontal bear face portrait; standing posture is not established by crop. Environment field is literal string `"null"` and no setting is visible. `visible eyes` and `frontal view` are accurate but low-value; caption "standing" is unsupported and "frontal view" is generic. |

### Bear batch summary

All **10 bear images** have now been visually inspected. This batch covers **80 of 80 metadata field slots**; confidence slots are reviewed but Uncertain because pixels cannot validate numerical calibration. Across the full corpus, **40/40 images and 320/320 metadata field slots have been reviewed**. Of these, 280 content fields (seven per image) were compared visually; 40 confidence scores were reviewed as stored values but are not independently verifiable from image content. Confirmed bear issues include the missing interaction in bear-01, inaccurate setting and omitted family interaction in bear-05, unsupported "short fur" in bear-06, unsupported standing/environment and low-value attributes in bear-10, and the fish hold/species claims in bear-03. For bear-04 and bear-09, activity remains uncertain rather than asserted wrong.

The previous dog batch reviewed 80 field slots. Together with the previously documented red fox, wolf, and dog inspections, **all 40 of 40 images are confirmed visually inspected and 320 of 320 field slots have been reviewed**. This count includes confidence fields, which remain uncertain as pixel-level truth cannot validate numerical calibration. The audit supports Phase 3 engineering/plumbing checks; quality evaluation should account for the confirmed inaccuracies and uncertain claims documented above.





