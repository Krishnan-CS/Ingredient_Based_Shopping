"""Generate src/data/vocabulary.json from a compact table.

Edit the tables below, then run:  python3 scripts/build-vocabulary.py
Each ingredient line is:  id | Display name | synonym; synonym; ...
Synonyms are matched after normalization (case, punctuation and percentages ignored).
"""
import json
import os

INGREDIENTS = """
refined-wheat-flour | Refined wheat flour | maida; refined flour; refined wheat flour maida; wheat flour refined; refined wheat flour (maida); maida refined wheat flour; wheat flour maida; enriched wheat flour; wheat flour; maida refined wheat flour
whole-wheat-flour | Whole wheat flour | atta; wheat flour atta; whole wheat atta; whole wheat flour atta; wholemeal wheat flour; wheat flour atta
wheat | Wheat | wheat grains; whole wheat; wheat bran
whole-wheat-flakes | Whole wheat flakes | wheat flakes; whole wheat flakes
wheat-gluten | Wheat gluten | gluten; vital gluten; vital wheat gluten
semolina | Semolina | suji; sooji; rava
oats | Oats | rolled oats; oat flakes; whole oats; whole grain oats; oat; jumbo oats
corn-meal | Corn meal | maize meal; corn grits; corn; corn flakes; corn grits
corn-starch | Corn starch | maize starch; cornflour; corn flour; white dextrin; dextrin
starch | Starch | edible starch; modified starch; native starch; tapioca starch; potato starch
rice | Rice | rice meal; rice flour; rice grits; broken rice; brown rice; brown rice flakes; rice flakes; rice crispy
puffed-rice | Puffed rice | murmura; kurmura
rice-crispies | Rice crispies | rice crisps; crisp rice
potato | Potato | potatoes; potato flakes; dehydrated potato; potato powder; dehydrated potato flakes
chickpea-flour | Chickpea flour | besan; gram flour; bengal gram flour; gram meal; chana flour; chickpeas flour; bengal gram flour besan; gram pulse flour; husked dew gram flour; chana dal; chana dal flour
moth-bean-flour | Moth bean flour | moth flour; matki flour; moth dal flour; moth dal flour; tepary beans flour; tepary beans moth dal flour; dew gram flour
lentils | Lentils | dal; lentil; moong dal; masoor dal; urad dal
peas | Peas | green peas
peanuts | Peanuts | groundnuts; peanut; groundnut
almonds | Almonds | almond; sliced almonds; almond
cashews | Cashews | cashew; cashew nuts; cashew kernels
raisins | Raisins | raisin; dried grapes; black raisins
dates | Dates | date
pumpkin-seeds | Pumpkin seeds | pumpkin
flax-seeds | Flax seeds | flaxseeds; linseed; alsi; flax; flax seed
chia-seeds | Chia seeds | chia
sesame-seeds | Sesame seeds | sesame; til
ragi | Ragi | finger millet; ragi flour; finger millet flour; nachni; ragi finger millet
jowar | Jowar | sorghum; jowar flour; sorghum flour; jowar soghum; jowar sorghum
bajra | Bajra | pearl millet; bajra flour; bajra pearl millet
foxtail-millet | Foxtail millet | kangni; foxtail
kodo-millet | Kodo millet | kodo
little-millet | Little millet | kutki
barnyard-millet | Barnyard millet | sanwa
millet | Millet (unspecified) | millet flour; multi millet; mixed millets
barley | Barley | barley malt
malt-extract | Malt extract | malt; malted barley; barley malt extract; malt extract powder; malted barley extract
palm-oil | Palm oil | refined palm oil; palmolein; refined palmolein; palmolein oil; refined palmolein oil; palm fat; edible vegetable fat palm; hydrogenated vegetable fat palm; palm; edible vegetable oil palmolein; palm oil
palm-kernel-oil | Palm kernel oil | hydrogenated edible vegetable oil palm kernel oil
sunflower-oil | Sunflower oil | refined sunflower oil; high oleic sunflower oil; seasoning oil
rice-bran-oil | Rice bran oil | rice bran; refined rice bran oil; ricebran oil; rice brand oil; rice bran oil
cottonseed-oil | Cottonseed oil | cotton seed oil; refined cottonseed oil; cotton seed; refined cotton seed oil
groundnut-oil | Groundnut oil | peanut oil; ground nut
soybean-oil | Soybean oil | soyabean oil; refined soybean oil; refined soyabean oil; soya oil
sesame-oil | Sesame oil | til oil
corn-oil | Corn oil |
canola-oil | Canola oil | rapeseed oil
vegetable-oil | Vegetable oil (unspecified) | edible vegetable oil; vegetable oil; edible vegetable oils; refined vegetable oil; edible vegetable oils
vegetable-fat | Vegetable fat (unspecified) | edible vegetable fat; vegetable fat; vegetable fats; fractionated vegetable fat; edible vegetable fats; interesterified vegetable fat; edible vegetable fats; interesterified
hydrogenated-vegetable-fat | Hydrogenated vegetable fat | hydrogenated vegetable fats; hydrogenated vegetable oil; vanaspati; partially hydrogenated vegetable oil; hydrogenated edible vegetable oil; interesterified hydrogenated vegetable fat
sal-fat | Sal fat |
cocoa-butter | Cocoa butter |
butter | Butter |
ghee | Ghee | clarified butter
sugar | Sugar | refined sugar; cane sugar; sugar syrup; powdered sugar; icing sugar; unrefined sugar
invert-sugar | Invert sugar syrup | invert sugar; invert syrup
liquid-glucose | Liquid glucose | glucose syrup; glucose
dextrose | Dextrose |
maltodextrin | Maltodextrin |
jaggery | Jaggery | gur; jaggery powder; jaggery syrup
honey | Honey |
brown-sugar | Brown sugar |
fructose | Fructose | fructose syrup
maltitol | Maltitol |
caramel | Caramel | caramel colour
milk | Milk | toned milk; whole milk; fresh milk
milk-solids | Milk solids | milk powder; skimmed milk powder; whole milk powder; dairy solids; milk solid; skim milk powder
whey | Whey | whey powder; whey solids
milk-protein | Milk protein | milk protein concentrate; casein; caseinate
cheese | Cheese | cheese powder
cream | Cream |
egg | Egg | eggs; egg yolk; egg powder
cocoa-solids | Cocoa solids | cocoa powder; cocoa; cocoa mass; cocoa liquor
chocolate | Chocolate | compound chocolate; milk chocolate; choco covering; choco cream; milk chocolate coating; dark chocolate
water | Water |
salt | Salt | iodised salt; iodized salt; common salt; edible common salt; edible salt; table salt; himalayan pink salt; pink salt
black-salt | Black salt | kala namak; rock salt
yeast | Yeast | yeast extract; yeast extract powder
spices | Spices and condiments | spices & condiments; spices and condiments; spices; condiments; mixed spices; spice; spices condiments; mixed spices; garam masala; spice extract blend; curry spice extract blend; spices and condiments; spice extract
chilli | Chilli | red chilli; chilli powder; red chilli powder; chili; chillies; green chilli; chilli puree; red chilly powder; chilli flakes; chillies
garlic | Garlic | garlic powder; garlic paste; dehydrated garlic; dried garlic
onion | Onion | onion powder; dehydrated onion; onions; toasted onion powder
ginger | Ginger | ginger powder; dry ginger; dried ginger; dry ginger powder; dried ginger powder
turmeric | Turmeric | turmeric powder; haldi
black-pepper | Black pepper | pepper; black pepper powder; black pepper bits; black pepper seeds and powder; white pepper
cumin | Cumin | jeera; cumin seeds; cumin powder
coriander | Coriander | coriander powder; dhania; coriander seeds and powder
mint | Mint | pudina; mint leaves; mint leaves powder
tomato | Tomato | tomato paste; tomato powder; tomato puree; tomatoes; tomato pulp
mango | Mango | mango pulp; mango pulp concentrate; mango concentrate; mango powder; dried mango powder
fruit | Fruit (unspecified) | dry fruits and nuts; dry fruits nuts; mixed fruit; fruit pulp; fruits; mixed fruit pulp; mixed fruit pulp blend; mix fruit pulp; dehydrated fruits; dry fruits
vegetables | Vegetables (unspecified) | vegetables; dehydrated vegetables; mixed vegetables; dehydrated vegetables
vinegar | Vinegar | natural vinegar; synthetic vinegar
soy-sauce | Soy sauce | soybean sauce; soya sauce; soya sauce powder; soy sauce powder
soy | Soy | soya; soybean; soya flour; soy flour; soya protein; soy protein; soya flakes; defatted soya
soy-lecithin | Soy lecithin | soya lecithin; lecithin
protein-isolate | Protein isolate | soy protein isolate; whey protein isolate
dietary-fibre | Dietary fibre | inulin; oat fibre; fibre
vitamins | Vitamins | vitamin; vitamins and minerals; vitamin premix; vitamins mineral; vitamins minerals; fortified with vitamin a d; vitamin a d
minerals | Minerals | mineral; mineral premix
flavouring | Flavouring | flavour; flavours; flavouring substances; natural flavouring substances; nature identical flavouring substances; artificial flavouring substances; artificial flavouring substance; natural and nature identical flavouring substances; added flavour; added flavours; flavouring; flavoring; flavor; natural flavour; natural flavours; natural flavors; natural flavouring substance; nature identical flavouring substance; nature identical flavoring substance; nature identical flavouring substances mango; nature identical and natural flavouring substances; natural flavours and natural flavouring substances; added natural or nature identical flavouring substances; mango flavours; nature identical artificial flavouring substances; artificial flavour; dark chocolate flavour
emulsifier | Emulsifier | emulsifiers; permitted emulsifiers; emulsifying agent
raising-agent | Raising agent | raising agents; leavening agent; leavening agents
acidity-regulator | Acidity regulator | acidity regulators; acidifier; citric acid; citric acid powder
stabiliser | Stabiliser | stabilizer; stabilizers; stabilisers
thickener | Thickener | thickeners
preservative | Preservative | preservatives; class ii preservative
antioxidant | Antioxidant | antioxidants; ascorbic acid; rosemary extract
colour | Colour | colours; permitted colour; natural colour; synthetic food colour; colour (caramel); food colour
humectant | Humectant | humectants
flavour-enhancer | Flavour enhancer | flavour enhancers; msg; monosodium glutamate; flavou enhancer
flour-treatment-agent | Flour treatment agent | flour improver; improver; dough conditioner
anticaking-agent | Anticaking agent | anti caking agent; anticaking agents; silicon dioxide
glazing-agent | Glazing agent |
sweetener | Sweetener (non-sugar) | sweeteners; artificial sweetener; sucralose; stevia
vanilla | Vanilla |
coconut | Coconut | desiccated coconut; coconut powder
nuts | Nuts (unspecified) | mixed nuts; nut; nuts

noodles | Noodles | instant noodles; noodls
seasoning | Seasoning mix | seasoning; tastemaker; masala tastemaker; masala mix; sprinkler mix; sprinkler mix topping; instant noodle powder; topping
seeds | Seeds (unspecified) | seeds; mixed seeds; nuts seeds; nuts and seeds
cereal-mix | Cereal mix | cereal; cereal products
flour-mix | Flour mix | flour blend; multigrain flour
quinoa | Quinoa |
cranberry | Cranberry | sliced cranberry; sweetened dried cranberry; dried cranberry
date-syrup | Date syrup |
papaya | Papaya | papaya pulp; dehydrated papaya; dried papaya
banana | Banana | banana pulp
pear | Pear | pear pulp
apple | Apple | apple juice; apple pulp
pineapple | Pineapple | pineapple juice; pineapple pulp
orange | Orange | orange juice
grape | Grape | grape juice
guava | Guava | guava pulp; gauva pulp
strawberry | Strawberry | strawberry pulp
lemon | Lemon | lemon juice; lemon juice concentrate; lemon powder
carrot | Carrot | carrots
cabbage | Cabbage |
beans | Beans | green beans
celery | Celery |
clove | Clove | cloves; clove powder
cardamom | Cardamom | cardamom powder; green cardamom powder; elaichi
nutmeg | Nutmeg | nutmeg powder
mace | Mace | mace powder
cinnamon | Cinnamon | cinnamon powder
aniseed | Aniseed | aniseed powder; star anise powder; star anise; saunf
fennel | Fennel | fennel powder; fennel seeds and powder
fenugreek | Fenugreek | fenugreek powder; methi; methi leaf; kasuri methi
caraway | Caraway |
asafoetida | Asafoetida | hing
bay-leaf | Bay leaf | bay leaves
long-pepper | Long pepper | long pepper powder; pipli
ajwain | Ajwain | ajwai seeds and powder; carom seeds
schezwan-pepper | Sichuan pepper | schezwan pepper; szechuan pepper
hydrolysed-vegetable-protein | Hydrolysed vegetable protein | hydrolyzed vegetable protein; hydrolised vegetable protein; hvp
hydrolysed-groundnut-protein | Hydrolysed groundnut protein | hydrolysed groundnut protein
sequestrant | Sequestrant | sequestrant e
antifoaming-agent | Antifoaming agent | antifoaming agents
"""

# Group id | name | synonyms ; ... | members (ingredient ids, space-separated) | rationale
GROUPS = """
added-sugars | Added sugars | sugars | sugar invert-sugar liquid-glucose dextrose maltodextrin jaggery honey brown-sugar fructose malt-extract caramel date-syrup | Sugars and syrups added during manufacture, including jaggery, honey and malt extract. Maltodextrin is included because it behaves like sugar in the body. Date syrup is counted. Fruit pulp, fruit juice and milk are not.
palm-oil-group | Palm oil and derivatives | palm oil derivatives | palm-oil palm-kernel-oil | Palm oil, palmolein and palm kernel oil. Unspecified "vegetable oil/fat" is not included because the label does not say it is palm.
milk-and-dairy | Milk and dairy | dairy; milk products | milk milk-solids whey milk-protein cheese cream butter ghee | Ingredients made from milk. Relevant for lactose or milk-protein avoidance and vegan diets.
millets | Millets | millet grains | ragi jowar bajra foxtail-millet kodo-millet little-millet barnyard-millet millet | Small-grained cereals promoted as traditional Indian grains.
refined-flours | Refined flours | refined grains | refined-wheat-flour corn-starch starch noodles | Refined (non-wholegrain) flours and starches.
gluten-sources | Gluten sources | gluten containing cereals | refined-wheat-flour whole-wheat-flour wheat whole-wheat-flakes wheat-gluten semolina barley malt-extract noodles | Ingredients from wheat or barley. Oats are left out because uncontaminated oats are gluten-free.
hydrogenated-fats | Hydrogenated fats | trans fat sources | hydrogenated-vegetable-fat | Hydrogenated fats can contain trans fats.
whole-grains | Whole grains | wholegrains | whole-wheat-flour wheat whole-wheat-flakes oats ragi jowar bajra foxtail-millet kodo-millet little-millet barnyard-millet millet barley | Whole cereal grains and their whole flours.
nuts-and-peanuts | Nuts and peanuts | tree nuts; nut allergens | almonds cashews peanuts nuts hydrolysed-groundnut-protein groundnut-oil | Tree nuts and peanuts, for allergy avoidance.
soy-group | Soy and soy products | soy products | soy soy-lecithin soy-sauce soybean-oil | Ingredients from soybeans. Highly refined soybean oil is included to be cautious.
additives | Additives (any) | food additives | emulsifier raising-agent acidity-regulator stabiliser thickener preservative antioxidant colour humectant flavour-enhancer flour-treatment-agent anticaking-agent glazing-agent sweetener sequestrant antifoaming-agent | Any additive class listed on the label.
"""


def parse_ingredients(text):
    out = []
    for line in text.strip().splitlines():
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("|")]
        syns = [s.strip() for s in parts[2].split(";") if s.strip()] if len(parts) > 2 else []
        out.append({"id": parts[0], "name": parts[1], "synonyms": syns})
    return out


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


if __name__ == "__main__":
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    vocab = {"ingredients": parse_ingredients(INGREDIENTS), "groups": parse_groups(GROUPS)}
    with open(os.path.join(root, "src", "data", "vocabulary.json"), "w") as f:
        json.dump(vocab, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"{len(vocab['ingredients'])} ingredients, {len(vocab['groups'])} groups")
