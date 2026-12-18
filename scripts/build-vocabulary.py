"""Generate src/data/vocabulary.json from a compact table.

Edit the tables below, then run:  python3 scripts/build-vocabulary.py
Each ingredient line is:  id | Display name | synonym; synonym; ... [| en:off-id; ... [| diet=origin; ...]]
Synonyms are matched after normalization (case, punctuation and percentages ignored).
The optional fourth field lists Open Food Facts ingredient-taxonomy ids that mean this ingredient;
the catalog importer uses them when a label's text matches no synonym.
The optional fifth field is the diet origin of a food whose recipe or source varies: "vegan=maybe" for
chocolate, which may contain milk, or taurine, which may be animal-derived. It applies only when the label
lists no parts ("Chocolate", not "Chocolate (sugar, cocoa solids)"), and makes the diet "unknown" ("maybe")
or "no".
The same field may name, with "as=id", a plainer ingredient that the term also counts as: "Hydrogenated palm oil"
is in hydrogenated fats and still matches an exclusion of "Palm oil" (with its groups). A label entry maps to one
term, so this is how one entry belongs to both.
OFF_ALLERGENS maps OFF allergen tags to our terms; OFF_STOP_LIST names broad OFF taxonomy parents
that must never be used to resolve an ingredient (see the importer's parent walk).
Every OFF id may map to one term only; the script refuses to write a vocabulary that breaks this.

Additives are generated, not hand-written: one term per E-number additive that appears in the latest
India snapshot (data/raw/openfoodfacts/<date>/), named and classed from OFF's additives taxonomy saved
there, with the corrections in src/data/curation/additives.json. Reading the snapshot needs DuckDB, so
run this in the ibs conda env.
"""
import glob
import gzip
import json
import os
import re
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPSHOTS = os.path.join(ROOT, "data", "raw", "openfoodfacts")
ADDITIVES_CURATION = os.path.join(ROOT, "src", "data", "curation", "additives.json")

INGREDIENTS = """
refined-wheat-flour | Refined wheat flour | maida; refined flour; refined wheat flour maida; wheat flour refined; refined wheat flour (maida); maida refined wheat flour; wheat flour maida; enriched wheat flour; wheat flour; maida refined wheat flour | en:maida; en:refined-wheat-flour; en:wheat-flour
whole-wheat-flour | Whole wheat flour | atta; wheat flour atta; whole wheat atta; whole wheat flour atta; wholemeal wheat flour; wheat flour atta; chakki fresh atta; resultant atta | en:atta; en:whole-wheat-flour; en:resultant-atta
wheat | Wheat | wheat grains; whole wheat; wheat bran; wheat fibre; wheat fiber | en:wheat; en:wheat-bran; en:whole-wheat; en:wheat-fiber
whole-wheat-flakes | Whole wheat flakes | wheat flakes; whole wheat flakes | en:wheat-flakes; en:whole-wheat-flakes
wheat-gluten | Wheat gluten | gluten; vital gluten; vital wheat gluten; wheat protein; vital wheat protein; isolated wheat protein; hydrolysed wheat protein; hydrolyzed wheat protein | en:gluten; en:vital-wheat-gluten; en:wheat-gluten
semolina | Semolina | suji; sooji; rava; rawa | en:semolina
oats | Oats | rolled oats; oat flakes; whole oats; whole grain oats; oat; jumbo oats; instant oats | en:oat; en:oat-flakes
corn-meal | Corn meal | maize meal; corn grits; corn; corn flakes; corn grits; degermed corn grits; popping corn | en:corn; en:corn-flakes
corn-starch | Corn starch | maize starch; cornflour; corn flour | en:corn-flour; en:corn-starch
starch | Starch | edible starch; modified starch; native starch | en:modified-starch; en:starch
rice | Rice | rice meal; rice flour; rice grits; broken rice; brown rice; brown rice flakes; rice flakes; rice crispy; flattened rice; poha; rice starch; flaked rice; rice flake | en:brown-rice; en:rice; en:rice-flakes; en:rice-flour; en:rice-meal; en:rice-starch
puffed-rice | Puffed rice | murmura; kurmura | en:puffed-rice
rice-crispies | Rice crispies | rice crisps; crisp rice | en:rice-crispies
potato | Potato | potatoes; potato flakes; dehydrated potato; potato powder; dehydrated potato flakes | en:dehydrated-potato-flakes; en:potato; en:potato-flakes
chickpea-flour | Chickpea flour | besan; gram flour; bengal gram flour; gram meal; chana flour; chickpeas flour; bengal gram flour besan; gram pulse flour; husked dew gram flour; chana dal flour; roasted bengal gram flour; bengal gram dal flour; bengal gram dhal flour; chickpeas pulse flour; gram dal flour | en:chickpea-flour
moth-bean-flour | Moth bean flour | moth flour; matki flour; moth dal flour; moth dal flour; tepary beans flour; tepary beans moth dal flour; dew gram flour
lentils | Lentils | dal; lentil; moong dal; masoor dal; urad dal; black gram; black gram dal; urad; green gram; toor dal; arhar dal; split pulse moong; moth dal; dew bean; tepary beans; tapary beans; pulses; moong; toor dhal; tur dal; toovar dal; thuvar dhal; tuvar dal; arhar toor dal; urad dhal; urd dal; urid dal; udad dal; urid dhal; black gram dhall; blackgram dal; black gram splits; blackgram splits; red gram; red gram dal; green gram dal; split green gram; husked green gram; split green gram dal; greengram dal; moongdal; yellow moong dal; masoor dal dhuli; masur whole; red lentil dal; red lentils; udad dal flour; urad dal flour; black gram lentil flour; black gram flour; green gram lentil flour; green gram dal flour; moong dal flour; black matpe flour | en:lentils; en:black-gram; en:mung-bean; en:toor-dal; en:moth-bean; en:pulse
peas | Peas | green peas | en:green-peas
peanuts | Peanuts | groundnuts; peanut; groundnut; roasted peanuts; roasted peanut; peanut protein; hydrolysed groundnut protein; hydrolyzed groundnut protein; hydrolysed peanut protein; hydrolyzed peanut protein; ground nut; ground nuts; groundnut kernels; roasted groundnuts; roasted groundnut | en:peanut; en:roasted-peanuts; en:hydrolysed-groundnut-protein; en:hydrolysed-peanut-protein
almonds | Almonds | almond; sliced almonds; almond; badam; almond bits | en:almond
cashews | Cashews | cashew; cashew nuts; cashew kernels; cashew bits | en:cashew-nuts; en:cashew-bits
raisins | Raisins | raisin; dried grapes; black raisins; green raisins; kishmish; kismis; long raisins; brown raisins; black raisin; seedless black raisins; seedless green raisins; yellow raisin; yellow raisins; raisins black; golden raisins; munakka | en:raisin
dates | Dates | date; wet dates | en:date
pumpkin-seeds | Pumpkin seeds | pumpkin
flax-seeds | Flax seeds | flaxseeds; linseed; alsi; flax; flax seed | en:flax; en:flax-seed
chia-seeds | Chia seeds | chia | en:chia
sesame-seeds | Sesame seeds | sesame; til | en:sesame; en:sesame-seeds
ragi | Ragi | finger millet; ragi flour; finger millet flour; nachni; ragi finger millet; ragi millet flour | en:finger-millet
jowar | Jowar | sorghum; jowar flour; sorghum flour; jowar soghum; jowar sorghum; jowar flakes; sorghum flakes | en:sorghum; en:sorghum-flour
bajra | Bajra | pearl millet; bajra flour; bajra pearl millet | en:pearl-millet
foxtail-millet | Foxtail millet | kangni; foxtail | en:foxtail-millet
kodo-millet | Kodo millet | kodo | en:kodo-millet
little-millet | Little millet | kutki | en:little-millet
barnyard-millet | Barnyard millet | sanwa | en:barnyard-millet
millet | Millet (unspecified) | millet flour; multi millet; mixed millets; millet grain | en:millet-flour; en:millet
barley | Barley | barley malt | en:barley
malt-extract | Malt extract | malt; malted barley; barley malt extract; malt extract powder; malted barley extract; malt product | en:barley-malt-extract; en:malt; en:malt-extract; en:malted-barley
palm-oil | Palm oil | refined palm oil; palmolein; refined palmolein; palmolein oil; refined palmolein oil; palm fat; edible vegetable fat palm; palm; edible vegetable oil palmolein; palm oil; olein oil; olein; refined palmolien oil; palmolien; refined palmolien; palmolien oil; palmolen; paimolein; palmoelin; palmoline; palmonien; palmofein; faimolein; palmnolein; almolein; palm and palm kernel oil; palm oil and palm kernel oil; palm oil palm kernel oil | en:palm-olein; en:palm; en:palm-fat; en:palm-oil; en:refined-palm-oil; en:refined-palmolein-oil
palm-kernel-oil | Palm kernel oil | | en:palm-kernel-oil
hydrogenated-palm-oil | Hydrogenated palm oil | hydrogenated palm fat; hydrogenated vegetable fat palm; hydrogenated palmolein; hydrogenated palmolein oil; edible vegetable hydrogenated fat palm oil | en:hydrogenated-palm-oil; en:hydrogenated-palm-fat | as=palm-oil
hydrogenated-palm-kernel-oil | Hydrogenated palm kernel oil | hydrogenated edible vegetable oil palm kernel oil; hydrogenated edible vegetable oil palm kernel | en:hydrogenated-palm-kernel-oil | as=palm-kernel-oil
sunflower-oil | Sunflower oil | refined sunflower oil; high oleic sunflower oil | en:high-oleic-sunflower-oil; en:refined-sunflower-oil; en:sunflower-oil
rice-bran | Rice bran | | en:rice-bran
rice-bran-oil | Rice bran oil | refined rice bran oil; ricebran oil; rice brand oil; rice bran oil; refined ricebran oil | en:rice-bran-oil
cottonseed-oil | Cottonseed oil | cotton seed oil; refined cottonseed oil; cotton seed; refined cotton seed oil | en:cottonseed-oil
hydrogenated-cottonseed-oil | Hydrogenated cottonseed oil | hydrogenated cotton seed oil | en:hydrogenated-cottonseed-oil | as=cottonseed-oil
groundnut-oil | Groundnut oil | peanut oil; refined groundnut oil; refined edible groundnut oil; filtered groundnut oil; cold pressed groundnut oil; ground nut oil; groundnut oil filtered | en:peanut-oil
soybean-oil | Soybean oil | soyabean oil; refined soybean oil; refined soyabean oil; soya oil | en:soya-oil
hydrogenated-soybean-oil | Hydrogenated soybean oil | hydrogenated soyabean oil; hydrogenated soya oil; hydrogenated soy oil; hydrogenated soya bean oil; partially hydrogenated soybean oil; partially hydrogenated soyabean oil | en:hydrogenated-soy-oil | as=soybean-oil
sesame-oil | Sesame oil | til oil; gingelly oil | en:sesame-oil
corn-oil | Corn oil | | en:corn-oil
canola-oil | Canola oil | rapeseed oil; low erucic rapeseed oil | en:canola-oil; en:rapeseed-oil
vegetable-oil | Vegetable oil (unspecified) | edible vegetable oil; vegetable oil; edible vegetable oils; refined vegetable oil; edible vegetable oils; edible oil; refined edible oil; seasoning oil | en:refined-vegetable-oil; en:vegetable-oil
vegetable-fat | Vegetable fat (unspecified) | edible vegetable fat; vegetable fat; vegetable fats; fractionated vegetable fat; fractionated vegetable fats; fractioned vegetable fat; edible vegetable fats; interesterified vegetable fat; edible vegetable fats; interesterified; bakery shortening | en:vegetable-fat; en:bakery-shortening
hydrogenated-vegetable-fat | Hydrogenated vegetable fat | hydrogenated vegetable fats; hydrogenated vegetable oil; vanaspati; partially hydrogenated vegetable oil; hydrogenated edible vegetable oil; interesterified hydrogenated vegetable fat; hydrogenated oils; hydrogenated oil; hydrogenated edible vegetable fat; hydrogenated edible vegetable fats; partially hydrogenated edible vegetable oil; partially hydrogenated vegetable fat; vanaspati ghee; vegetable ghee | en:hydrogenated-vegetable-fat; en:hydrogenated-vegetable-oil; en:partially-hydrogenated-vegetable-oil; en:hydrogenated-oil
sal-fat | Sal fat | | en:sal-fat
cocoa-butter | Cocoa butter | | en:cocoa-butter
butter | Butter | | en:butter
ghee | Ghee | clarified butter; desi ghee; cow ghee; cow milk ghee; pure ghee; buffalo ghee; pure cow ghee | en:clarified-butter; en:ghee
sugar | Sugar | refined sugar; cane sugar; sugar syrup; powdered sugar; icing sugar; unrefined sugar | en:cane-sugar; en:icing-sugar; en:sugar; en:sugar-syrup; en:unrefined-sugar
invert-sugar | Invert sugar syrup | invert sugar; invert syrup | en:invert-sugar; en:invert-sugar-syrup
liquid-glucose | Liquid glucose | glucose syrup; glucose; high maltose syrup | en:glucose; en:glucose-syrup
dextrose | Dextrose | d glucose; dextrose monohydrate | en:dextrose
maltodextrin | Maltodextrin | | en:maltodextrin
jaggery | Jaggery | gur; jaggery powder; jaggery syrup | en:jaggery
honey | Honey | | en:honey
brown-sugar | Brown sugar | | en:brown-sugar
fructose | Fructose | fructose syrup | en:fructose; en:fructose-syrup
maltitol | Maltitol |
caramel | Caramel | | | vegan=maybe
milk | Milk | toned milk; whole milk; fresh milk; double toned milk; skimmed milk; standardised milk; skim milk; pasteurized double toned milk; pasteurised toned milk; pasteurized toned milk | en:milk; en:whole-milk; en:double-toned-milk; en:skimmed-milk
milk-solids | Milk solids | milk powder; skimmed milk powder; whole milk powder; dairy solids; milk solid; skim milk powder; dairy whitener; milk snf; snf; solids not fat; milk solids not fat; smp; milksolids; skimmed milk powder smp | en:milk-powder; en:milk-solids; en:skimmed-milk-powder; en:whole-milk-powder
whey | Whey | whey powder; whey solids; whey protein isolate; whey protein; lactose rich deproteinized whey permeate powder; whey protein blend; whey permeate; whey protein concentrate; ultrafiltered whey protein concentrate; whey protein hydrolysate; hydrolysed whey protein; hydrolyzed whey protein; hydrolysed whey protein isolate; hydrolyzed whey protein isolate; whey peptides | en:whey; en:whey-powder; en:whey-protein; en:whey-protein-isolate; en:whey-protein-blend
milk-protein | Milk protein | milk protein concentrate; casein; caseinate; milk protein isolate; milk proteins | en:casein; en:caseinate; en:milk-protein-concentrate
cheese | Cheese | cheese powder | en:cheese; en:cheese-powder
cream | Cream | | en:cream
egg | Egg | eggs; egg yolk; egg powder; egg white; egg albumen; dried egg; whole egg powder | en:egg; en:egg-powder; en:egg-white; en:egg-yolk
cocoa-solids | Cocoa solids | cocoa powder; cocoa; cocoa mass; cocoa liquor | en:cocoa; en:cocoa-powder; en:cocoa-solids
chocolate | Chocolate | compound chocolate; choco covering; choco cream; dark chocolate; dark chocolate paste | en:chocolate; en:dark-chocolate | vegan=maybe
white-chocolate | White chocolate | white compound; white compound chocolate; white chocolate chips | en:white-chocolate
milk-chocolate | Milk chocolate | milk chocolate; milk chocolate coating | en:milk-chocolate; en:milk-chocolate-coating
water | Water | potable water; ro purified water; purified water; drinking water; ro water | en:water; en:ro-purified-water
salt | Salt | iodised salt; iodized salt; common salt; edible common salt; edible salt; table salt; himalayan pink salt; pink salt; edible iodized salt; rock salt; sodium chloride; sendha namak; sendha salt; sainda namak; saindhava lavana; himalayan rock salt; edible iodised salt; refined iodised salt; iodised common salt; safed namak; white salt; iodised sali; iodised sat; iodised sait; iodised satt | en:himalayan-pink-salt; en:iodised-salt; en:pink-salt; en:salt; en:rock-salt; en:sodium-chloride
black-salt | Black salt | kala namak | en:black-salt
yeast | Yeast | yeast extract; yeast extract powder | en:yeast; en:yeast-extract; en:yeast-extract-powder
spices | Spices and condiments | spices & condiments; spices and condiments; spices; condiments; mixed spices; spice; spices condiments; mixed spices; garam masala; spice extract blend; curry spice extract blend; spices and condiments; spice extract; spice mix; masala | en:garam-masala; en:mixed-spices; en:spice; en:spice-extract
chilli | Chilli | red chilli; chilli powder; red chilli powder; chili; chillies; green chilli; chilli puree; red chilly powder; chilli flakes; chillies; red chillies; red chili; chilly; green chillies; red chili pepper; jalapeno; green chili; kashmiri chilli; kashmiri chilli powder; kashmiri red chilli; kashmiri red chilli powder; kashmiri mirch; yellow chilli; yellow chilli powder; red chilly; chilly powder; green chilly; chili powder; chilli pepper; chili pepper; chilli pepper powder; green chilies; red chilli bits; chilli bits; hot chilli; chilli red long; lal mirch; hari mirch; degi mirch | en:red-chili-pepper; en:green-chili-pepper; en:jalapeno-pepper
garlic | Garlic | garlic powder; garlic paste; dehydrated garlic; dried garlic; garlic bits; garlic flakes; garlic granules | en:dried-garlic; en:garlic; en:garlic-paste; en:garlic-powder
onion | Onion | onion powder; dehydrated onion; onions; toasted onion powder | en:dehydrated-onion; en:onion; en:onion-powder
ginger | Ginger | ginger powder; dry ginger; dried ginger; dry ginger powder; dried ginger powder | en:ginger; en:ginger-powder
turmeric | Turmeric | turmeric powder; haldi | en:turmeric; en:turmeric-powder
black-pepper | Black pepper | pepper; black pepper powder; black pepper bits; black pepper seeds and powder; white pepper; piper nigrum | en:black-pepper; en:black-pepper-powder; en:pepper; en:white-pepper; en:piper-nigrum
cumin | Cumin | jeera; cumin seeds; cumin powder; cumin seed; cumin seed bits; roasted cumin powder; cuminum cyminum; shah jeera; white cumin; jeera powder | en:cumin; en:cumin-seeds
coriander | Coriander | coriander powder; dhania; coriander seeds and powder | en:coriander
mint | Mint | pudina; mint leaves; mint leaves powder | en:mint
tomato | Tomato | tomato paste; tomato powder; tomato puree; tomatoes; tomato pulp | en:tomato; en:tomato-powder; en:tomato-pulp; en:tomato-puree
mango | Mango | mango pulp; mango pulp concentrate; mango concentrate; mango powder; dried mango powder; amchur; amchur powder; dry mango powder; alphonso mango pulp | en:mango; en:amchur; en:alphonso-mango-pulp
fruit | Fruit (unspecified) | dry fruits and nuts; dry fruits nuts; mixed fruit; fruit pulp; fruits; mixed fruit pulp; mixed fruit pulp blend; mix fruit pulp; dehydrated fruits; dry fruits; fruit; fruit products; dried fruits | en:mixed-fruit; en:dried-fruit
vegetables | Vegetables (unspecified) | vegetables; dehydrated vegetables; mixed vegetables; dehydrated vegetables; dried vegetables | en:dried-vegetables
vinegar | Vinegar | natural vinegar; synthetic vinegar | en:vinegar
soy-sauce | Soy sauce | soybean sauce; soya sauce; soya sauce powder; soy sauce powder | en:soy-sauce
soy | Soy | soya; soybean; soya flour; soy flour; soya protein; soy protein; soya flakes; defatted soya; soy protein isolate; soya protein isolate; soyabean; soya bean; texturized soy protein; soy nuggets; soyabeans; soya chunks | en:soy-protein; en:soy-protein-isolate; en:soya; en:soya-flour; en:soybean
soy-lecithin | Soy lecithin | soya lecithin; e322 from soy; e322 from soya; e322 soya; emulsifier e322 from soy; soya lecithin e322; soy lecithin e322; e322i soy lecithin; soy lecithin e322i; soy lecithin 322; lecithin of soya; lecithin from soya bean; lecithin from soy; lecithin from soya; natural soy lecithin; soya lecithin 322; soy lecithin ins 322 | en:soya-lecithin
protein-isolate | Protein isolate (unspecified) | protein isolate | | vegan=maybe
dietary-fibre | Dietary fibre | inulin; oat fibre; fibre; dietary fiber; oligofructose; fructooligosaccharides; fructo oligosaccharides | en:inulin; en:oat-fibre; en:fiber; en:oligofructose; en:fructooligosaccharide
vitamins | Vitamins | vitamin; vitamins and minerals; vitamin premix; vitamins mineral; vitamins minerals; fortified with vitamin a d; vitamin a d; vitamin b2; vitamin b3; riboflavin; niacinamide; niacin; tocopheryl acetate | en:vitamins; en:niacinamide; en:tocopheryl-acetate
minerals | Minerals | mineral; mineral premix; potassium iodide; salts of magnesium; salts of calcium; salts of sodium; salt of sodium; minerals premix; mineral pre mix; magnesium salts; calcium salts | en:minerals; en:potassium-iodide
flavouring | Flavouring | flavour; flavours; flavouring substances; natural flavouring substances; nature identical flavouring substances; artificial flavouring substances; artificial flavouring substance; natural and nature identical flavouring substances; added flavour; added flavours; flavouring; flavoring; flavor; natural flavour; natural flavours; natural flavors; natural flavouring substance; nature identical flavouring substance; nature identical flavoring substance; nature identical flavouring substances mango; nature identical and natural flavouring substances; natural flavours and natural flavouring substances; added natural or nature identical flavouring substances; mango flavours; nature identical artificial flavouring substances; artificial flavour; dark chocolate flavour; natural flavouring; nature identical flavouring; nature identical flavour; flavouring substance; nature identical flavoring substances; artificial flavoring substances; artificial flavouring; as flavouring agent; vanillin; ethyl vanillin; nature identical; nature identical and artificial; natural and nature identical; used as natural flavouring agent; used as flavouring agents; used as flavouring agent; artificial flavouring substances vanilla; artificial flavouring substances chocolate; natural and nature identical flavouring substance; used as natural flavouring substances; used as natural flavouring substance; natural identical flavouring substances; natural identical flavouring substance; natural flavouring agent; permitted flavours; permitted flavour; flavours natural; natural flavoring substance; natural flavoring substances; nature identical and artificial flavouring substance; synthetic flavour; synthetic flavor; synthetic flavours; vanilla flavour; vanilla flavouring substances; artificial vanilla flavour; artificial vanilla flavouring substances; chocolate flavour; natural chocolate flavour; nature identical chocolate flavor; nature identical chocolate flavour; chocolate flavouring substances; lemon flavour; orange flavour; strawberry flavouring substances; mango flavour; nature identical flavouring substance vanillin; added flavours natural; contains added flavours natural; flavours natural flavouring substances; used as part of flavouring agent; nature identical and artificial mango flavouring substances | en:flavouring; en:natural-flavouring; en:nature-identical-flavouring; en:artificial-flavouring; en:flavouring-substance; en:vanillin; en:ethylvanillin; en:natural-and-nature-identical
emulsifier | Emulsifier | emulsifiers; permitted emulsifiers; emulsifying agent; emulsifier of vegetable; permitted emulsifier; emulsifier of vegetable origin | en:emulsifier; en:permitted-emulsifier
raising-agent | Raising agent | raising agents; leavening agent; leavening agents; baking powder | en:raising-agent; en:baking-powder
acidity-regulator | Acidity regulator | acidity regulators; acidifier | en:acidity-regulator
stabiliser | Stabiliser | stabilizer; stabilizers; stabilisers | en:stabiliser
thickener | Thickener | thickeners | en:thickener
preservative | Preservative | preservatives; class ii preservative; contains permitted class ii preservative; contains permitted class ii preservatives; permitted class ii preservative; permitted class ii preservatives; class ii preservatives | en:preservative; en:permitted-class-ii-preservative
antioxidant | Antioxidant | antioxidants; rosemary extract; permitted antioxidant | en:antioxidant
colour | Colour | colours; permitted colour; synthetic food colour; food colour; contains permitted synthetic food colour; contains permitted synthetic food colours; food colours; synthetic food colours; permitted food colour; food color; permitted synthetic food colour | en:colour
natural-colour | Natural colour | natural colour; contains permitted natural colour; contains permitted natural food colour; natural food colour; permitted natural colour; natural colours; natural food colours | en:natural-colour
humectant | Humectant | humectants | en:humectant
flavour-enhancer | Flavour enhancer | flavour enhancers; flavou enhancer | en:flavour-enhancer
flour-treatment-agent | Flour treatment agent | flour improver; improver; dough conditioner; improvers; bread improver | en:flour-treatment-agent
anticaking-agent | Anticaking agent | anti caking agent; anticaking agents | en:anti-caking-agent
glazing-agent | Glazing agent | | en:glazing-agent
sweetener | Sweetener (non-sugar) | sweeteners; artificial sweetener; sweetener | en:sweetener
vanilla | Vanilla | | en:vanilla
coconut | Coconut | desiccated coconut; coconut powder | en:coconut; en:desiccated-coconut
nuts | Nuts (unspecified) | mixed nuts; nut; nuts | en:nut; en:tree-nut

noodles | Noodles | instant noodles; noodls; noodle | en:noodle | vegetarian=maybe
seasoning | Seasoning mix | seasoning; tastemaker; masala tastemaker; masala mix; sprinkler mix; sprinkler mix topping; instant noodle powder | | vegan=maybe
fractionated-fat | Fractionated fat (source not stated) | fractionated fat; fractionated fats; fractioned fat | | vegetarian=maybe; vegan=maybe
taurine | Taurine | l taurine; taurina | en:taurine | vegetarian=maybe; vegan=maybe
enzymes | Enzymes (source not stated) | enzyme; enzymes; digestive enzyme; digestive enzymes; natural digestive enzymes; improver enzyme; improve enzyme; enzyme blend; proprietary enzyme blend; enzyme preparations; other enzymes; protease enzyme; neutral protease; amylase enzyme | en:enzyme | vegetarian=maybe; vegan=maybe
named-enzymes | Enzymes (lactase, xylanase, bromelain, papain…) | lactase; lactase enzyme; b galactosidase enzyme; xylanase; cellulase; hemicellulase; bromelain; papain; papain powder; bromelain and papain | en:lactase; en:xylanase; en:cellulase
margarine | Margarine | margarin | en:margarine | vegan=maybe
gum-base | Gum base | gum base; chewing gum base | en:gum-base | vegetarian=maybe; vegan=maybe
seeds | Seeds (unspecified) | seeds; mixed seeds
cereal-mix | Cereal mix | cereal; cereal products | en:cereal
flour-mix | Flour mix | flour blend; multigrain flour | en:flour-blend
quinoa | Quinoa | quinoa flakes; extruded quinoa flakes | en:quinoa
cranberry | Cranberry | sliced cranberry; sweetened dried cranberry; dried cranberry | en:cranberry
curry-leaves | Curry leaves | curry leaf; kadi patta; kari patta; curry patta; dried curry leaves; dehydrated curry leaves; curry leaves powder; curry leaf powder; fried curry leaves; roasted curry leaves
sugarcane-juice | Sugarcane juice | sugar cane juice; ganne ka ras | en:sugarcane-juice
sugarcane-juice-concentrate | Sugarcane juice concentrate | concentrated sugarcane juice; sugarcane juice concentrate; concentrated sugar cane juice
microbial-rennet | Microbial rennet | microbial coagulating enzyme; microbial coagulant; microbial enzyme; made from microbial enzyme | en:microbial-rennet; en:microbial-coagulating-enzyme
nigella-seeds | Nigella seeds (kalonji) | kalonji; kalonji seeds; kalaunji; nigella; nigella sativa
wheat-starch | Wheat starch | | en:wheat-starch
date-syrup | Date syrup | dates syrup
papaya | Papaya | papaya pulp; dehydrated papaya; dried papaya | en:papaya
banana | Banana | banana pulp | en:banana
pear | Pear | pear pulp | en:pear
apple | Apple | apple juice; apple pulp | en:apple; en:apple-juice; en:apple-pulp
pineapple | Pineapple | pineapple juice; pineapple pulp | en:pineapple; en:pineapple-juice
orange | Orange | orange juice | en:orange; en:orange-juice
orange-oil | Orange oil (essential oil) | orange essential oil; sweet orange oil; orange peel oil | en:orange-essential-oil
grape | Grape | grape juice | en:grape; en:grape-juice
guava | Guava | guava pulp; gauva pulp | en:guava
strawberry | Strawberry | strawberry pulp | en:strawberry
lemon | Lemon | lemon juice; lemon juice concentrate; lemon powder | en:lemon; en:lemon-juice; en:lemon-powder
carrot | Carrot | carrots; carrot bits; carrot pieces; carrot flakes | en:carrot
cabbage | Cabbage | | en:cabbage
beans | Beans | green beans; french beans | en:beans; en:green-bean
celery | Celery | | en:celery
clove | Clove | cloves; clove powder | en:clove
cardamom | Cardamom | cardamom powder; green cardamom powder; elaichi; small cardamom; green cardamom; choti elaichi; elaichi powder | en:cardamom
black-cardamom | Black cardamom | big cardamom; large cardamom; badi elaichi; badi elaichi powder; kali elaichi; moti elaichi; black cardamom powder; big cardamom powder; large cardamom powder | en:black-cardamom; en:big-cardamom; en:large-cardamom
nutmeg | Nutmeg | nutmeg powder | en:nutmeg
mace | Mace | mace powder | en:mace
cinnamon | Cinnamon | cinnamon powder; cassia bark; cassia; dalchini; cinnamomum zeylanicum; taj; taj dalchini; dalchini taj | en:cinnamon; en:cinnamon-powder; en:cassia-bark
aniseed | Aniseed | aniseed powder; star anise powder; star anise; saunf | en:aniseed; en:star-anise
fennel | Fennel | fennel powder; fennel seeds and powder; fennel seeds; fennel seed | en:fennel; en:fennel-seed
fenugreek | Fenugreek | fenugreek powder; methi; methi leaf; kasuri methi; dehydrated kasuri methi leaves | en:fenugreek
caraway | Caraway | | en:caraway
asafoetida | Asafoetida | hing; compounded asafoetida | en:asafoetida
bay-leaf | Bay leaf | bay leaves | en:bay-leaf
long-pepper | Long pepper | long pepper powder; pipli; piper longum; pippali | en:long-pepper; en:piper-longum
ajwain | Ajwain | ajwai seeds and powder; carom seeds; carom seed; ajowan; bishop s weed | en:ajwain
schezwan-pepper | Sichuan pepper | schezwan pepper; szechuan pepper | en:sichuan-pepper
hydrolysed-vegetable-protein | Hydrolysed vegetable protein | hydrolyzed vegetable protein; hydrolised vegetable protein; hvp | en:hydrolysed-vegetable-protein
sequestrant | Sequestrant | sequestrant e | en:sequestrant
antifoaming-agent | Antifoaming agent | antifoaming agents
potato-starch | Potato starch | potato starch | en:potato-starch
tapioca | Tapioca | tapioca starch; cassava; sabudana; sago; tapioca pearls | en:cassava; en:sago; en:tapioca
beetroot | Beetroot | beet root; beet; beetroot powder | en:beetroot
radish | Radish | mooli; radish powder | en:radish
sweet-potato | Sweet potato | shakarkandi | en:sweet-potato
yam | Yam | suran; elephant foot yam | en:yam
chicken | Chicken | chicken meat; chicken powder; chicken extract; chicken fat | en:chicken
mutton | Mutton | goat meat; lamb; sheep meat | en:goat-meat; en:lamb; en:mutton
beef | Beef | beef extract; beef fat | en:beef
pork | Pork | lard; bacon; ham; pork fat | en:lard; en:pork
meat | Meat (unspecified) | meat extract; meat powder | en:meat
fish | Fish | fish powder; dried fish; fish extract; anchovy; tuna; fish sauce | en:anchovy; en:fish; en:fish-sauce
prawn | Prawn | prawns; shrimp; shrimps; dried shrimp; shrimp powder | en:king-prawns; en:shrimp
fish-oil | Fish oil | fish oil; omega 3 fish oil | en:fish-oil
gelatin | Gelatin | gelatine; gelatin powder; ins 441; e441; ins 428; e428 | en:e428; en:e441; en:fish-gelatine; en:gelatin-powder; en:pork-gelatin
collagen | Collagen | collagen peptides; hydrolysed collagen | en:collagen
chickpeas | Chickpeas | bengal gram; chickpea; chana; kabuli chana; kala chana; whole bengal gram; bengal gram dal; split pulse bengal gram; gram dhal; chana dal; bengal gram splits; bengalgram splits; roasted gram; roasted bengal gram; roasted chana; roasted chana dal; fried gram dal; roasted bengal gram dal; gram dal; bengal gram dhall; husked bengal gram; channa dal; split chick peas; split chickpeas; chick peas | en:chickpea; en:dried-chickpea; en:gram-dhal
tamarind | Tamarind | imli; tamarind pulp; tamarind paste; tamarind extract | en:tamarind
mustard | Mustard | mustard seeds; mustard seed; rai; mustard powder; yellow mustard | en:mustard; en:mustard-seed
mustard-oil | Mustard oil | kachi ghani mustard oil; sarson oil; mustard seed oil | en:mustard-oil
coconut-oil | Coconut oil | refined coconut oil; virgin coconut oil | en:coconut-oil
hydrogenated-coconut-oil | Hydrogenated coconut oil | hydrogenated coconut oils; partially hydrogenated coconut oil | en:hydrogenated-coconut-oil | as=coconut-oil
olive-oil | Olive oil | extra virgin olive oil; virgin olive oil | en:olive-oil
coffee | Coffee | coffee beans; coffee powder; instant coffee; instant coffee powder; roasted coffee; coffee extract | en:coffee; en:coffee-beans; en:coffee-powder; en:instant-coffee
caffeine | Caffeine | | en:caffeine
tea | Tea | tea leaves; black tea; green tea; tea extract; green tea extract | en:tea; en:green-tea; en:black-tea
chicory | Chicory | chicory root | en:chicory
milk-fat | Milk fat | milkfat; butter oil; anhydrous milk fat; cow milk fat; cow s milk fat; milk fat from cow s milk; buffalo milk fat | en:milkfat; en:anhydrous-milk-fat
dairy-products | Dairy products (unspecified) | dairy product | en:dairy
curd | Curd | dahi; yogurt; yoghurt | en:curd; en:yogurt
lactose | Lactose | milk sugar | en:lactose
live-cultures | Live cultures | active culture; active cultures; live culture; probiotic culture; lactic acid bacteria; probiotics; probiotic; active lactic culture; active lactic cultures; probiotic bacterial strains | en:microbial-culture; en:active-lactic-culture; en:probiotics
herbs | Herbs (unspecified) | herb; mixed herbs; dried herbs | en:herb
oregano | Oregano | dried oregano; oregano bits | en:oregano
basil | Basil | dried basil; tulsi | en:basil
parsley | Parsley | dried parsley | en:parsley
lime | Lime | lime juice | en:lime
watermelon | Watermelon | | en:watermelon
blueberry | Blueberry | blueberries | en:blueberry
hazelnuts | Hazelnuts | hazelnut | en:hazelnut
pistachios | Pistachios | pistachio; pista | en:pistachio-nuts
sunflower-seeds | Sunflower seeds | sunflower seed | en:sunflower-seed
saffron | Saffron | kesar | en:saffron
paprika | Paprika | paprika powder | en:paprika
capsicum-extract | Capsicum extract | | en:capsicum-extract | as=e160c
makhana | Makhana | fox nuts; fox nut; lotus seeds; phool makhana; popped lotus seeds; popped lotus seed | en:makhana
pea-protein | Pea protein | pea protein isolate | en:pea-protein
walnuts | Walnuts | walnut; walnut kernels; akhrot | en:walnut; en:walnut-kernel
amla | Amla | indian gooseberry; emblica officinalis; amalaki | en:indian-gooseberry
liquorice | Liquorice | mulethi; glycyrrhiza glabra; licorice | en:liquorice
khoya | Khoya | khoa; mawa
raspberry | Raspberry | raspberries | en:raspberry
pomegranate | Pomegranate | pomegranate seeds; pomegranate seed; pomegranate juice; anardana | en:pomegranate; en:pomegranate-seeds; en:pomegranate-juice
apricot | Apricot | apricots | en:apricot
plum | Plum | plums | en:plum
peach | Peach | peaches | en:peach
fig | Fig | figs; anjeer | en:fig
blackcurrant | Blackcurrant | black currant; black currants; blackcurrants | en:blackcurrant
litchi | Litchi | lychee | en:lychee
cucumber | Cucumber | | en:cucumber
spinach | Spinach | spinach powder; palak | en:spinach; en:spinach-powder
leek | Leek | leeks | en:leek
chives | Chives | | en:chives
capsicum | Capsicum | bell pepper; red pepper; red bell pepper; green capsicum | en:capsicum-annuum; en:red-bell-pepper
rosemary | Rosemary | | en:rosemary
thyme | Thyme | | en:thyme
poppy-seeds | Poppy seeds | khus khus; poppy seed | en:poppyseed
"""

# Group id | name | synonyms ; ... | members (ingredient ids, space-separated) | rationale
GROUPS = """
added-sugars | Added sugars | sugars | sugar invert-sugar liquid-glucose dextrose maltodextrin jaggery honey brown-sugar fructose malt-extract caramel date-syrup sugarcane-juice-concentrate | Sugars and syrups added during manufacture, including jaggery, honey and malt extract. Maltodextrin is included because it behaves like sugar in the body. Date syrup is counted. Fruit pulp, fruit juice and milk are not.
palm-oil-group | Palm oil and derivatives | palm oil derivatives | palm-oil palm-kernel-oil hydrogenated-palm-oil hydrogenated-palm-kernel-oil | Palm oil, palmolein and palm kernel oil, hydrogenated or not. Unspecified "vegetable oil/fat" is not included because the label does not say it is palm.
milk-and-dairy | Milk and dairy | dairy; milk products | milk milk-solids whey milk-protein cheese cream butter ghee milk-chocolate white-chocolate milk-fat dairy-products curd lactose khoya | Ingredients made from milk. Relevant for lactose or milk-protein avoidance and vegan diets.
millets | Millets | millet grains | ragi jowar bajra foxtail-millet kodo-millet little-millet barnyard-millet millet | Small-grained cereals promoted as traditional Indian grains.
refined-flours | Refined flours | refined grains | refined-wheat-flour corn-starch starch noodles potato-starch tapioca wheat-starch | Refined (non-wholegrain) flours and starches.
gluten-sources | Gluten sources | gluten containing cereals | refined-wheat-flour whole-wheat-flour wheat whole-wheat-flakes wheat-gluten semolina barley malt-extract noodles wheat-starch | Ingredients from wheat or barley. Oats are left out because uncontaminated oats are gluten-free.
hydrogenated-fats | Hydrogenated fats | trans fat sources | hydrogenated-vegetable-fat hydrogenated-palm-oil hydrogenated-palm-kernel-oil hydrogenated-soybean-oil hydrogenated-coconut-oil hydrogenated-cottonseed-oil | Hydrogenated fats can contain trans fats. A named hydrogenated oil, such as hydrogenated palm oil, also counts as that oil.
whole-grains | Whole grains | wholegrains | whole-wheat-flour wheat whole-wheat-flakes oats ragi jowar bajra foxtail-millet kodo-millet little-millet barnyard-millet millet barley | Whole cereal grains and their whole flours.
nuts-and-peanuts | Nuts and peanuts | tree nuts; nut allergens | almonds cashews peanuts nuts groundnut-oil hazelnuts pistachios walnuts | Tree nuts and peanuts, for allergy avoidance. Includes groundnut (peanut) oil, which the Peanuts ingredient alone does not; hydrolysed groundnut protein counts as Peanuts.
soy-group | Soy and soy products | soy products | soy soy-lecithin soy-sauce soybean-oil hydrogenated-soybean-oil | Ingredients from soybeans. Highly refined soybean oil is included to be cautious.
additives | Additives (any) | food additives | emulsifier raising-agent acidity-regulator stabiliser thickener preservative antioxidant colour humectant flavour-enhancer flour-treatment-agent anticaking-agent glazing-agent sweetener sequestrant antifoaming-agent | Any additive class listed on the label.
meat-and-poultry | Meat and poultry | meat products; poultry | chicken mutton beef pork meat | Flesh of land animals and birds, and fats rendered from them (such as lard). Ruled out for vegetarian, eggetarian, vegan and Jain diets.
fish-and-seafood | Fish and seafood | seafood; fish products | fish prawn fish-oil | Fish, crustaceans and their oils, sauces and extracts. Ruled out for vegetarian, eggetarian, vegan and Jain diets.
eggs | Eggs and egg products | egg products | egg | Whole egg, yolk, white and egg powder. Ruled out for vegetarian, vegan and Jain diets; allowed for eggetarian.
gelatin-and-collagen | Gelatin and collagen | animal gelatin | gelatin collagen | Gelatin and collagen are made from animal skin and bones. Ruled out for vegetarian, eggetarian, vegan and Jain diets.
bee-products | Bee products | bee product | honey | Honey comes from bees. Ruled out for vegan and Jain diets.
root-vegetables | Root vegetables | underground vegetables; kandmool | onion garlic potato potato-starch carrot ginger beetroot radish sweet-potato yam tapioca leek | Vegetables that grow underground, which Jain diets avoid. Dried ginger is included to be cautious. Turmeric is left out because dried turmeric is widely accepted; this is a judgement call that is easy to change here.
"""


def _list(field):
    return [s.strip() for s in field.split(";") if s.strip()]

# Open Food Facts allergen tags → our term (an ingredient or a group).
OFF_ALLERGENS = """
en:peanuts | peanuts
en:nuts | nuts-and-peanuts
en:milk | milk-and-dairy
en:gluten | gluten-sources
en:soybeans | soy-group
en:sesame-seeds | sesame-seeds
en:eggs | eggs
en:fish | fish-and-seafood
en:crustaceans | fish-and-seafood
en:molluscs | fish-and-seafood
en:celery | celery
"""

# Broad OFF taxonomy parents. The importer never resolves an ingredient by walking up to one of these:
# "vegetable oil" on a label must not become a specific oil, and "flavouring" says nothing about the source.
OFF_STOP_LIST = """
en:vegetable-oil en:vegetable-oil-and-fat en:vegetable-fat en:oil-and-fat en:fat en:oil
en:flavouring en:natural-flavouring en:spice en:condiment en:herb en:plant en:vegetable en:fruit
en:cereal en:cereal-flour en:flour en:starch en:sugar-or-sweetener en:additive en:food-additive
en:e-number en:colour en:emulsifier en:preservative en:thickener en:stabiliser en:nut en:seed
en:legume en:pulse en:dairy en:meat en:fish en:animal-product
"""


def parse_ingredients(text):
    out = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        item = {"id": parts[0], "name": parts[1], "synonyms": _list(parts[2]) if len(parts) > 2 else []}
        if len(parts) > 3 and _list(parts[3]):
            item["offIds"] = _list(parts[3])
        if len(parts) > 4 and _list(parts[4]):
            origin = dict(pair.split("=", 1) for pair in _list(parts[4]))
            if "as" in origin:
                item["countsAs"] = origin.pop("as").split()
            for diet, value in origin.items():
                if diet not in ("vegetarian", "vegan") or value not in ("no", "maybe"):
                    raise SystemExit(f'{parts[0]}: diet origin "{diet}={value}" is not vegetarian|vegan=no|maybe')
            if origin:
                item["dietOrigin"] = origin
                item["handWritten"] = True
        out.append(item)
    return out


def parse_pairs(text):
    """Lines of `en:off-tag | term-id`."""
    pairs = []
    for line in text.strip().splitlines():
        if line.strip():
            tag, term = [p.strip() for p in line.split("|")]
            pairs.append((tag, term))
    return pairs


def check_unique_off_ids(vocab):
    """Every OFF id (ingredient or allergen tag) must map to exactly one term."""
    errors = []
    for key in ("offIds", "offAllergenIds"):
        owner = {}
        for term in vocab["ingredients"] + vocab["groups"]:
            for off_id in term.get(key, []):
                if off_id in owner and owner[off_id] != term["id"]:
                    errors.append(f'{key}: "{off_id}" maps to both "{owner[off_id]}" and "{term["id"]}"')
                owner[off_id] = term["id"]
    return errors


def parse_groups(text):
    out = []
    for line in text.strip().splitlines():
        gid, name, syns, members, rationale = [p.strip() for p in line.split("|")]
        out.append(
            {
                "id": gid,
                "name": name,
                "synonyms": [s.strip() for s in syns.split(";") if s.strip()],
                "members": members.split(),
                "rationale": rationale,
            }
        )
    return out




def normalize(name):
    """Same as src/domain/normalize.ts: accents, case and punctuation ignored."""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return re.sub(r"[^\w]+|_", " ", s).strip()


def latest_snapshot():
    dirs = sorted(d for d in glob.glob(os.path.join(SNAPSHOTS, "*")) if os.path.exists(os.path.join(d, "india.parquet")))
    if not dirs:
        raise SystemExit(f"No India snapshot with india.parquet under {SNAPSHOTS}")
    return dirs[-1]


def used_additive_tags(snapshot, taxonomy):
    """OFF additive tags that appear in the snapshot's ingredients_tags. A tag whose taxonomy entry lacks an
    E-number (OFF's en:e170 and en:e270) still counts when its id is a code."""
    try:
        import duckdb
    except ImportError:
        raise SystemExit("DuckDB is needed to read the snapshot: run this script in the ibs conda env") from None
    path = os.path.join(snapshot, "india.parquet").replace("'", "''")
    rows = duckdb.sql(f"SELECT DISTINCT unnest(ingredients_tags) FROM read_parquet('{path}')").fetchall()
    return sorted(
        t for (t,) in rows if t in taxonomy and (taxonomy[t].get("e_number") or _CODE.match(t.split(":", 1)[1]))
    )


_CODE = re.compile(r"^e(\d+)([a-z]*)$")


def code_forms(code):
    """E322 -> e322, e 322, ins 322, ins322, 322; sub-letters (e500ii) also in spaced form, as normalize() leaves "500(ii)"."""
    num, suffix = _CODE.match(code).groups()
    forms = [f"e{num}{suffix}", f"e {num}{suffix}", f"ins {num}{suffix}", f"ins{num}{suffix}", f"{num}{suffix}"]
    if suffix:
        forms += [f"e{num} {suffix}", f"e {num} {suffix}", f"ins {num} {suffix}", f"{num} {suffix}"]
    return forms


def off_common_name(entry):
    """OFF names additives "E330 - Citric acid"; keep the part after the dash."""
    name = (entry.get("name") or {}).get("en", "")
    return name.split(" - ", 1)[1].strip() if " - " in name else ""


def additive_terms(taken):
    """Generate additive ingredient terms and class groups. `taken` maps normalized names already owned by
    hand-written terms; a generated name that collides is dropped (hand-written wins) and reported."""
    curation = json.load(open(ADDITIVES_CURATION))
    snapshot = latest_snapshot()
    taxonomy = json.load(gzip.open(os.path.join(snapshot, "additives-taxonomy.json.gz")))
    groups = {g["id"]: {**g, "members": list(g["general"])} for g in curation["classGroups"]}
    listed = {}
    for g in curation["classGroups"]:
        for code in g["codes"]:
            listed.setdefault(code, []).append(g["id"])
    terms, dropped = [], []
    for tag in used_additive_tags(snapshot, taxonomy):
        code = tag.split(":", 1)[1]
        if code in curation["skip"] or not _CODE.match(code):
            continue
        entry = taxonomy[tag]
        common = curation["names"].get(code) or off_common_name(entry)
        label = "E" + code[1:]
        term = {"id": code, "name": f"{label} {common}" if common else label}
        names = [term["name"]] + code_forms(code) + ([common] if common else []) + curation["synonyms"].get(code, [])
        synonyms = []
        for n in names:
            key = normalize(n)
            if not key or key in [normalize(x) for x in synonyms]:
                continue
            if key in taken and taken[key] != code:
                dropped.append(f'{code}: "{n}" (owned by {taken[key]})')
                continue
            taken[key] = code
            synonyms.append(n)
        if synonyms and normalize(synonyms[0]) == normalize(term["name"]):
            synonyms = synonyms[1:]
        term["synonyms"] = synonyms
        term["offIds"] = [tag]
        origin = {}
        for diet in ("vegetarian", "vegan"):
            value = (entry.get(diet) or {}).get("en")
            if value in ("no", "maybe"):
                origin[diet] = value
        for diet, value in curation["dietOrigin"].get(code, {}).items():
            if value is None:
                origin.pop(diet, None)
            else:
                origin[diet] = value
        if origin:
            term["dietOrigin"] = origin
        terms.append(term)
        # Class groups: a curated code list wins outright; otherwise OFF's classes; otherwise the INS range.
        classes = {c.strip() for c in (entry.get("additives_classes") or {}).get("en", "").split(",") if c.strip()}
        member_of = listed.get(code) or [g["id"] for g in curation["classGroups"] if classes & set(g["offClasses"])]
        if not member_of:
            num = int(_CODE.match(code).group(1))
            member_of = [g["id"] for g in curation["classGroups"] if any(lo <= num <= hi for lo, hi in g.get("inRange", []))][:1]
        for gid in member_of:
            groups[gid]["members"].append(code)
        for gid in curation["extraGroups"].get(code, []):
            groups.setdefault(gid, None)
    class_groups = [
        {"id": g["id"], "name": g["name"], "synonyms": [], "members": g["members"], "rationale": g["rationale"]}
        for g in groups.values()
        if g is not None
    ]
    extra = {gid: [c for c, gs in curation["extraGroups"].items() if gid in gs and any(t["id"] == c for t in terms)] for gid in {g for gs in curation["extraGroups"].values() for g in gs}}
    return terms, class_groups, extra, dropped, os.path.basename(snapshot)


def check_unique_names(vocab):
    """Every name and synonym, after normalization, must belong to one term (as the TS and Python loaders check)."""
    owner, errors = {}, []
    for term in vocab["ingredients"] + vocab["groups"]:
        for name in [term["name"], *term.get("synonyms", [])]:
            key = normalize(name)
            if key and key in owner and owner[key] != term["id"]:
                errors.append(f'"{name}" belongs to both "{owner[key]}" and "{term["id"]}"')
            owner.setdefault(key, term["id"])
    return errors


def build():
    vocab = {"ingredients": parse_ingredients(INGREDIENTS), "groups": parse_groups(GROUPS)}
    taken = {}
    for term in vocab["ingredients"] + vocab["groups"]:
        for name in [term["name"], *term.get("synonyms", [])]:
            taken.setdefault(normalize(name), term["id"])
    additives, class_groups, extra, dropped, snapshot = additive_terms(taken)
    vocab["ingredients"] += additives
    vocab["groups"] += class_groups
    by_id = {g["id"]: g for g in vocab["groups"]}
    for gid, codes in extra.items():
        if gid not in by_id:
            raise SystemExit(f'additives.json extraGroups names unknown group "{gid}"')
        by_id[gid]["members"] += [c for c in codes if c not in by_id[gid]["members"]]
    by_id["additives"]["members"] += [t["id"] for t in additives]
    vocab["additivesFrom"] = snapshot
    terms = {t["id"]: t for t in vocab["ingredients"] + vocab["groups"]}
    for t in vocab["ingredients"]:
        for other in t.get("countsAs", []):
            if other not in terms or "members" in terms[other] or terms[other].get("countsAs"):
                raise SystemExit(f'{t["id"]}: "as={other}" must name a plain ingredient')
    for g in vocab["groups"]:
        unknown = [m for m in g["members"] if m not in terms]
        if unknown:
            raise SystemExit(f'Group "{g["id"]}" lists unknown members: {unknown}')
    if dropped:
        print(f"{len(dropped)} generated additive names dropped because a hand-written term owns them:")
        for d in dropped:
            print("  " + d)
    for tag, term_id in parse_pairs(OFF_ALLERGENS):
        if term_id not in terms:
            raise SystemExit(f'OFF_ALLERGENS: "{tag}" maps to unknown term "{term_id}"')
        terms[term_id].setdefault("offAllergenIds", []).append(tag)
    vocab["offStopList"] = [s.strip() for s in OFF_STOP_LIST.split() if s.strip()]
    errors = check_unique_off_ids(vocab) + check_unique_names(vocab)
    if errors:
        raise SystemExit("Vocabulary not written:\n  " + "\n  ".join(errors))
    return vocab


if __name__ == "__main__":
    vocab = build()
    with open(os.path.join(ROOT, "src", "data", "vocabulary.json"), "w") as f:
        json.dump(vocab, f, indent=2, ensure_ascii=False)
        f.write("\n")
    additives = sum(1 for t in vocab["ingredients"] if _CODE.match(t["id"]))
    print(f"{len(vocab['ingredients'])} ingredients ({additives} additives), {len(vocab['groups'])} groups")
