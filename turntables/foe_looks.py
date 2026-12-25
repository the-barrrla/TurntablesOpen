"""Облик врага для сцены «Появление» на телевизоре: силуэт, место, цвет света и цвет глаз каждому существу бестиария.

Силуэты рисует код: static/scenes-foe.js (движок, места, цвета) и static/foes-art*.js (сами облики). Здесь — только кому какой.
Строка таблицы: «слова | облик | свет | глаза | место | уточнения». Слова ищутся в английском и русском имени, первое совпадение решает;
сначала строки своего вида, потом общие (по ним находят облик и свои враги Мастера), потом облик вида по умолчанию.
Пустое место берётся из местности существа, а если её нет — из облика вида."""
import re

PLACES = [("forest", "Лес"), ("swamp", "Болото"), ("cave", "Пещера"), ("peaks", "Горы"), ("desert", "Пустыня"), ("crypt", "Склеп"), ("city", "Город"), ("sea", "Море"),
          ("ice", "Льды"), ("abyss", "Преисподняя"), ("astral", "Астрал"), ("field", "Поле"), ("sky", "Небо")]
HUES = [("fire", "Огонь"), ("blood", "Кровь"), ("rose", "Роза"), ("earth", "Земля"), ("gold", "Золото"), ("holy", "Святой свет"), ("bone", "Кость"), ("acid", "Кислота"), ("poison", "Яд"),
        ("fey", "Чары фей"), ("sea", "Морская глубина"), ("ice", "Лёд"), ("storm", "Гроза"), ("night", "Ночь"), ("shadow", "Тень"), ("arcane", "Магия")]
EYES = [("amber", "Янтарь"), ("red", "Красные"), ("gold", "Золото"), ("green", "Зелёные"), ("blue", "Синие"), ("violet", "Лиловые"), ("white", "Белые")]
ENV = [("под водой", "sea"), ("побереж", "sea"), ("арктик", "ice"), ("болот", "swamp"), ("пустын", "desert"), ("подзем", "cave"), ("лес", "forest"), ("гор", "peaks"), ("город", "city"), ("холм", "field"), ("луг", "field")]

RULES = {
    "dragon": """
tiamat|тиамат | hydra | blood | amber | abyss | heads=5
bahamut|бахамут | dragon | holy | gold | sky | horns=back,crest=1
turtle | turtle | sea | amber | sea |
sea serpent | serpent | sea | amber | sea | hood=0,crown=1
kobold | band | fire | amber | cave | race=kobold
faerie | dragon | fey | violet | forest | young=1,size=.62,horns=up
pseudodragon | dragon | earth | amber | forest | young=1,size=.62,horns=up
guard drake | beast | poison | amber | field | head=lizard,spikes=1,tail=low
wyvern|виверн | dragon | poison | amber | peaks | young=1,horns=up,size=.95
shadow dragon | dragon | shadow | white | crypt | horns=back
niv-mizzet | dragon | fire | blue | city | horns=back,crest=1
karkethzerethzerus | dragon | shadow | violet | peaks | horns=ram
red (dragon|greatwyrm)|красн | dragon | fire | amber | abyss | horns=back,crest=1
black (dragon|greatwyrm)|чёрн | dragon | acid | green | swamp | horns=ram
blue (dragon|greatwyrm)|син | dragon | storm | blue | desert | horns=one
white (dragon|greatwyrm)|бел | dragon | ice | blue | ice | horns=back,crest=1
green (dragon|greatwyrm)|зелён | dragon | poison | green | forest | horns=up,crest=1
brass|латун | dragon | gold | amber | desert | horns=back
bronze|бронз | dragon | sea | green | sea | horns=ram
copper|медн | dragon | earth | green | peaks | horns=bull
silver|серебр | dragon | ice | white | sky | horns=back,crest=1
gold|solar|золот|солнечн | dragon | gold | gold | sky | horns=antler
amethyst|аметист | dragon | arcane | violet | astral | horns=up
crystal|кристальн | dragon | ice | violet | ice | horns=up
emerald|изумруд | dragon | fey | green | peaks | horns=back
sapphire|сапфир | dragon | storm | white | cave | horns=up
topaz|топаз | dragon | gold | amber | desert | horns=ram
deep|глубин | dragon | arcane | violet | cave | horns=ram
lunar|лунн | dragon | bone | white | astral | horns=ram
moonstone | dragon | rose | violet | forest | horns=antler
time|времен | dragon | sea | gold | astral | horns=ram
""",
    "aberration": """
beholder|spectator|gauth|gazer|eye ?monger|death kiss|mindwitness|belashyrra|бехолдер|созерцател | beholder | arcane | red | cave |
eyedrake | dragon | arcane | red | cave | horns=up
elder brain dragon | dragon | arcane | violet | cave | horns=ram
elder brain|старший мозг | brain | rose | violet | cave | big=1
intellect devourer|neh-thalggu|пожиратель интеллект | brain | rose | violet | cave |
mind flayer|ulitharid|dyrrn|ceremorph|псилло|иллитид | flayer | arcane | violet | cave |
aboleth|morkoth|аболет | kraken | sea | red | sea |
grell|flumph|flapjack|cloaker|jammer | beholder | arcane | violet | cave | gas=1,tentacles=1
slaad tadpole | beast | poison | amber | swamp | head=toad,size=.7,w=230,h=280,hy=.6
slaad|слаад | troll | poison | red | astral | head=toad
chuul|чуул | scorp | sea | green | sea | shell=1,tail=0
gibbering mouther|esthetic|бормот | ooze | rose | amber | cave | many=1
otyugh|gaj|отиуг | kraken | poison | amber | swamp | head=0
neothelid|core spawn worm|psurlon|larva mage | worm | rose | violet | cave |
star spawn|core spawn|cosmic|otherworldly|horror|cradle|feyr|gargantua | star | arcane | white | astral |
cranium|мозгокрыс | swarm | rose | violet | cave | kind=rat
neogi|неоги | spider | blood | red | astral |
githzerai | solo | gold | gold | astral | race=elf,robe=1,cloak=0,arm=none,h=1.02
derro|dolgrim | band | shadow | white | cave | race=dwarf
choker|dolgaunt|gray slaad|berbalang|breath drinker|darkweaver|nothic|нотик | troll | shadow | green | cave | hair=1,tusks=0,belt=0
quori | ghost | arcane | violet | astral |
sharkbody | shark | sea | red | sea |
zodar | knight | shadow | white | astral | cloak=0
balhannoth | kraken | shadow | red | cave | head=0
storm herald|woe strider | mage | storm | white | sky |
""",
    "beast": """
wolf spider|паук|spider(?!.*swarm) | spider | poison | red | cave |
swarm of (bats)|рой летуч | swarm | night | red | cave | kind=bat
swarm of (rats)|рой крыс | swarm | bone | red | city | kind=rat
swarm of (quippers)|рой квипп | swarm | sea | red | sea | kind=fish
swarm of (ravens|black gulls)|рой ворон | swarm | shadow | red | crypt | kind=bat
swarm of poisonous snakes | hydra | poison | green | swamp | heads=7
swarm|рой | swarm | poison | red | swamp | kind=bug
dire wolf|\\bwolf\\b|волк | beast | night | amber | forest | head=wolf,pack=1
death dog|mastiff|jackal|hyena|\\bfox\\b|devil dog|собак|шакал|гиен|лис | beast | earth | amber | field | head=wolf,pack=1,size=.86
polar bear|белый медвед | beast | ice | blue | ice | head=bear,w=240
black bear|bear\\b|медвед | beast | earth | amber | forest | head=bear,w=240
badger|weasel|барсук|ласк | beast | earth | amber | forest | head=rat,size=.8
boar|swine|кабан|вепр|свин | beast | blood | red | forest | head=boar,tusks=tusk
lion|\\bлев\\b | beast | gold | amber | field | head=cat,mane=1
saber|саблезуб | beast | ice | amber | peaks | head=cat,tusks=fang
tiger|panther|lynx|\\bcat\\b|onyx|moorbounder|тигр|пантер|рысь|кошк | beast | earth | green | forest | head=cat,tail=up
giant elk|\\belk\\b|deer|almiraj|олен|лось | beast | fey | green | forest | head=stag,horns=antler
hare|hamster|заяц|хомяк | beast | earth | amber | field | head=rat,size=.72
ox|cow|aurochs|rothe|buffalo|бык|корова|тур\\b | beast | earth | red | field | head=bull,horns=bull,breath=1,w=280
rhinoceros|titanothere|носорог | beast | earth | red | field | head=boar,horn1=1,w=280,shag=0
goat|ram\\b|козёл|козел|баран | beast | earth | amber | peaks | head=goat,horns=ram
sea horse|морской кон | longneck | sea | amber | sea | sea=1,fin=1,size=.9
horse|pony|mule|camel|конь|лошад|мул|верблюд|пони | beast | holy | amber | field | head=horse
elephant|слон | beast | earth | amber | field | head=elephant,w=250,h=420
mammoth|мамонт | beast | ice | amber | ice | head=elephant,w=260,h=430,shag=1
crocodile|крокодил | beast | acid | amber | swamp | head=croc,w=260,h=260,hy=.62
toad|frog|croaker|жаб|лягушк | beast | poison | gold | swamp | head=toad,w=270,h=300,hy=.62
rat\\b|rat \\(|крыс | beast | bone | red | city | head=rat,tail=low
lizard|dimetrodon|ящериц | beast | poison | amber | cave | head=lizard,spikes=1,tail=low
octopus|tentacle|осьминог|щупал | kraken | sea | amber | sea |
shark|guppy|quipper|акул|квиппер | shark | sea | white | sea |
whale|dolphin|space eel|кит\\b|дельфин | shark | sea | blue | sea | size=.96
crab|краб | scorp | sea | amber | sea | shell=1,tail=0
scorpion|скорпион | scorp | earth | amber | desert |
beetle|жук | scorp | fire | amber | cave | shell=1,tail=0
centipede|constrictor|poisonous snake|snake|сороконож|змея|удав | serpent | poison | green | swamp | hood=0
wasp|\\bfly\\b|stirge|оса\\b|муха|стирг | mantis | poison | red | swamp | wings=1,size=.86
ligotti|giant ape|ape\\b|baboon|monkey|обезьян|бабуин | troll | earth | amber | forest | ape=1
owl\\b|сова | bird | night | gold | forest | head=owl
eagle|hawk|falcon|raven|vulture|gull|mollymawk|canary|goose|bat\\b|орёл|орел|ястреб|ворон|гриф|сокол|летуч | bird | storm | gold | peaks |
axe beak|топорокл | bird | earth | amber | field | crest=1
pteranodon|quetzalcoatlus|птеранодон|кетцалько | dragon | earth | amber | peaks | young=1,horns=back,size=.9
tyrannosaurus|allosaurus|velociraptor|deinonychus|clawfoot|fastieth|тираннозавр|аллозавр|велоцираптор | rex | earth | amber | forest |
plesiosaurus|плезиозавр | longneck | sea | amber | sea | sea=1,fin=1
brontosaurus|hadrosaurus|бронтозавр|гадрозавр | longneck | earth | amber | field | herd=1
triceratops|трицератопс | beast | earth | red | field | head=boar,horns=up,horn1=1,w=280,shag=0
ankylosaurus|stegosaurus|анкилозавр|стегозавр | beast | earth | amber | forest | head=lizard,spikes=1,w=260
""",
    "celestial": """
unicorn|единорог | beast | holy | gold | forest | head=horse,horn1=1
pegasus|пегас | beast | holy | blue | sky | head=horse,wings=feather
winged bull | beast | holy | gold | sky | head=bull,horns=bull,wings=feather,w=250
winged lion|felidar | beast | holy | gold | sky | head=cat,mane=1,wings=feather
ki-rin|ки-рин | beast | gold | gold | sky | head=stag,horn1=1,horns=antler
couatl|коатль | serpent | holy | gold | sky | crown=1
hound archon|equinal|musteval | troll | holy | gold | sky | head=wolf
avoral | bird | holy | gold | sky |
lantern archon|sunfly|living portent|starlight | wisp | holy | gold | sky |
kindori | shark | holy | gold | astral |
empyrean|fensir|эмпире | giant | holy | gold | sky | crown=1,beard=1
bariaur | rider | holy | gold | field | centaur=1,horns=ram
rilmani|dabus|reigar | solo | holy | gold | astral | robe=1,arm=staff,race=elf
""",
    "construct": """
monodrone | cog | gold | gold | astral | shape=ball,wings=1
duodrone | cog | gold | gold | astral | shape=cube
tridrone | cog | gold | gold | astral | shape=tri
quadrone | cog | gold | gold | astral | shape=cube,wings=1
pentadrone | cog | gold | gold | astral | shape=star
modron|модрон | cog | gold | gold | astral | shape=penta
flesh|cadaver|necro|плоти | troll | bone | green | crypt | tusks=0,fat=1
stone|clay|statue|runic|colossus of akros|каменн|глинян | golem | earth | amber | crypt | seed=4
iron|steel|warforged|colossus|juggernaut|marut|kolyarut|servant of leuk|железн|кован | golem | fire | amber | crypt | iron=1
animated armor|helmed horror|metallic peace|sentinel|shield guardian|доспех|ужас в шлеме | knight | storm | blue | crypt | cloak=0
flying sword|animated knife|rug|летающий меч|ковёр | blades | ice | blue | crypt |
scarecrow|carrionnete|пугало | scarecrow | earth | amber | field |
clockwork dragon|dragonbone | dragon | gold | amber | cave | horns=up
behir|cobra | serpent | gold | red | cave |
hellfire | engine | fire | red | abyss |
retriever|scout|bolter|screamer|hammerer|rig|robot | spider | gold | red | cave |
warbler|raptor|seeker | bird | gold | red | city |
hart|sable|chimera | beast | gold | red | field | head=stag,horns=antler
defender | beast | gold | red | city | head=wolf,shag=0,spikes=1
burning hands|lightning|cloudkill | flame | fire | gold | crypt |
thrull|homunculus|tiny servant|гомункул | imp | bone | amber | city |
autognome|gearkeeper | cog | gold | gold | city | shape=ball
""",
    "elemental": """
fire elemental|cinder|fire scion|magmin|murder comet|огненн | flame | fire | gold | abyss |
phoenix|феникс | bird | fire | gold | abyss | flame=1,crest=1
air elemental|dust|tempest|storm scion|cloud scion|stalker|smoke|mist hulk|steam|lightning|fluxcharger|animated breath|galvanice|blistercoil|воздуш|пыль|невидим | storm | storm | white | sky |
water|leviathan|marid|weird|водян|левиафан|марид | wave | sea | white | sea |
frost scion|rime hulk | golem | ice | blue | ice | glow=1
earth|mud hulk|stone scion|hill scion|galeb|xorn|flail|zaratan|земл|земел|галеб|зорн | golem | earth | amber | cave | glow=1,moss=1
myrmidon | knight | storm | white | astral | cloak=0
ice mephit|ледяной мефит | imp | ice | blue | ice |
(magma|smoke|steam) mephit|магменн | imp | fire | amber | abyss |
mephit|мефит | imp | earth | amber | cave |
salamander|fire snake|саламандр|огненная змея | serpent | fire | amber | abyss | arms=1,crown=1
efreeti|ифрит | demon | fire | amber | abyss | wings=0,horns=bull,flame=1,tail=0
djinni|джинн | giant | storm | blue | sky | storm=1,beard=1,belt=0
dao|дао\\b | giant | earth | amber | cave | horns=bull,beard=1
azer|азер | band | fire | gold | abyss | race=dwarf
gargoyle|горгуль | demon | bone | red | crypt | horns=up
firenewt|strider | band | fire | amber | abyss | race=lizard
chwinga|cradle | wisp | fey | green | forest |
""",
    "fey": """
annis|bheur|dusk hag|fate hag|green hag|sea hag|\\bhag\\b|карг | hag | acid | green | swamp |
sea fury | hag | sea | green | sea | pot=0
eladrin|эладрин | fey | fey | green | forest | crown=1,horns=none
dryad|alseid|lampad|naiad|oread|trostani|дриад|наяд | fey | fey | green | forest | crown=1
satyr|korred|сатир | fey | earth | amber | forest | horns=ram
pixie|sprite|quickling|пикси|спрайт|фея | fey | rose | white | forest | wings=1,horns=none,size=.8
redcap|nilbog|boggle|darkling|meenlock|красный колпак | band | blood | red | forest | race=goblin
hobgoblin|хобгоблин | band | fire | red | field | race=hobgoblin
blink dog|hound|гончая|пёс | beast | fey | green | forest | head=wolf,pack=1
lynx|cat\\b|рысь | beast | fey | green | forest | head=cat
giant ox | beast | fey | gold | field | head=bull,horns=bull,w=280
giant ram | beast | fey | gold | peaks | head=goat,horns=ram
goose|hawk|dohwar | bird | fey | gold | field |
steed | beast | fey | green | field | head=horse
""",
    "fiend": """
hell hound|howler|barghest|shoosuva|адская гончая | beast | fire | red | abyss | head=wolf,flame=1,pack=1
nightmare|кошмар | rider | fire | red | abyss | steed=1,flame=1
narzugon | rider | fire | red | abyss |
cerberus | beast | fire | red | abyss | head=wolf,heads=3,flame=1
demogorgon|демогоргон | troll | blood | red | abyss | head=ape,shag=1,size=1.04
orcus|оркус | demon | acid | red | crypt | head=goat,horns=ram,fat=1
baphomet|goristro|minotaur|бафомет|гористро | demon | blood | red | abyss | head=bull,horns=bull,wings=0,hoof=1
yeenoghu|gnoll|flind|maurezhi|йеногу | troll | blood | amber | abyss | head=wolf
juiblex|alkilith|джуиблекс | ooze | acid | red | abyss | many=1
zuggtmoy|зуггтмой | fungus | arcane | red | abyss |
balor|pit fiend|bael|moloch|zariel|балор|дьявол преисподней | demon | fire | amber | abyss | flame=1
marilith|yochlol|марилит | serpent | blood | red | abyss | arms=1,hood=0,crown=1
vrock|vulture|chicken|врок | bird | blood | red | abyss |
glabrezu|barlgura|draegloth|глабрезу|барлгура | troll | blood | red | abyss | head=wolf,horns=up
nalfeshnee|maelephant|boar|kow|налфешни | demon | blood | red | abyss | head=boar,wings=0,fat=1
hezrou|hydroloth|wastrilith|хезроу | troll | poison | red | swamp | head=toad
chasme|mezzoloth|dhergoloth|ice devil|ледяной дьявол|часм | mantis | ice | red | abyss | antenna=1
bone devil|spined|костяной дьявол | demon | bone | red | abyss | horns=up
chain devil|цепн | knight | blood | red | abyss | horned=0
imp|quasit|vargouille|bearded|бес\\b|квазит | imp | blood | amber | abyss |
lemure|manes|dretch|larva|wretch|nupperibo|cackler|rutterkin|лемур|дретч|маны | horde | blood | red | abyss |
succubus|erinyes|cambion|graz|суккуб|эриния|камбион | demon | rose | red | abyss | horns=up
amnizu|merregon|orthon|амницу | knight | fire | red | abyss |
babau|bulezau|demodand|slasher|tanarukk|бабау | troll | blood | red | abyss | head=goat,horns=up
molydeus | demon | blood | red | abyss | head=wolf,wings=0,hoof=1
nycaloth|nabassu | demon | shadow | red | abyss | horns=up
rakshasa|ракшас | troll | gold | green | city | head=cat
night hag|ночная карга | hag | arcane | violet | astral |
shadow demon|dybbuk|тене | ghost | shadow | violet | abyss |
arcanaloth|ultroloth|shemeshka|oinoloth|titivilus|sul khatesh | mage | arcane | violet | abyss |
sibriex | brain | blood | red | abyss | big=1
armanite | rider | blood | red | abyss | centaur=1,horns=up
hutijin|geryon | demon | ice | blue | abyss |
clown | solo | rose | red | astral | hat=1,arm=dagger
abishai|абишай | demon | fire | amber | abyss | horns=back
""",
    "giant": """
ettin|эттин | giant | earth | amber | peaks | heads=2,hair=1
cyclops|циклоп | giant | earth | amber | peaks | one=1,hair=1
troll|тролль | troll | poison | amber | swamp | hair=1
ogre|огр | troll | earth | amber | field | fat=1
oni\\b|они\\b | troll | night | red | city | horns=up,hair=1
frost|thrym|инеист|ледян | giant | ice | blue | ice | beard=1,helm=1
fire|surtur|огнен | giant | fire | amber | abyss | beard=1,flame=1
stone|skoraeus|каменн | giant | bone | amber | cave |
cloud|memnor|облачн | giant | holy | blue | sky | hair=1,crown=1
storm|stronmaus|tempest|штормов|грозов | giant | storm | white | sea | beard=1,crown=1,storm=1
fomorian|фомор | giant | arcane | green | cave | one=1,horns=bull
death giant|zombie|doomwake|reaper | giant | shadow | violet | crypt | horns=ram
hundred | giant | storm | white | peaks | raise=1,crown=1
braxat | troll | poison | red | desert | horns=bull
""",
    "humanoid": """
(?<!hob)goblin|krenko|splugoth|dagdra|(?<!хоб)гоблин | band | fire | amber | forest | race=goblin
hobgoblin|хобгоблин | band | fire | red | field | race=hobgoblin
bugbear|багбир|медвежат | troll | earth | amber | forest | head=bear
orog|\\borc\\b|half-orc|\\bорк | band | blood | red | field | race=orc
gnoll|гнолл | band | earth | red | desert | race=gnoll
winged kobold|kobold|кобольд | band | fire | amber | cave | race=kobold
lizard|lizardfolk|troglodyte|людоящер|троглодит | band | poison | amber | swamp | race=lizard
bullywug|grung|жаболюд|грунг | troll | poison | gold | swamp | head=toad,size=.86
kuo-toa|sahuagin|merfolk|triton|куо-тоа|сахуаг|мерфолк|тритон|русал | band | sea | amber | sea | race=fish
dragonborn|dragon chosen|half-red|драконорожд | solo | fire | amber | peaks | race=lizard,crest=1,w=60,arm=sword
wereboar|вепрь-обор | troll | blood | red | forest | head=boar,shag=1
werebear|медведь-обор | troll | earth | amber | forest | head=bear,shag=1
weretiger|leonin|tabaxi|тигр-обор|табакси | troll | gold | green | forest | head=cat
wererat|крыса-обор | troll | bone | red | city | head=rat,size=.9
wereraven|kenku|dire corby|кенку | band | shadow | red | city | race=bird
werewolf|loup|jackalwere|shifter|волк-обор|оборотен|шифтер | troll | night | amber | forest | head=wolf,shag=1
minotaur|минотавр | troll | blood | red | cave | head=bull,horns=bull
quaggoth|hadozee|кваггот | troll | bone | red | cave | ape=1
aarakocra|flier|ааракокр | bird | storm | gold | sky |
thri-kreen|kraul|три-крин|краул | mantis | earth | amber | desert | arms4=1,antenna=1
yuan-ti|юань-ти | serpent | poison | green | crypt | arms=1
tortle|тортл | turtle | sea | amber | sea | croc=1
warforged|lord of blades|кован | knight | fire | amber | city | cloak=0
giff|гифф | troll | earth | amber | astral | head=boar,tusks=1,fat=1
arachnomancer|lolth|matron|паукомант | spider | arcane | red | cave | rider=1
grimlock|xvart|ксварт|гримлок | band | shadow | white | cave | race=goblin
necromancer|death priest|yurtrus|biomancer|osybus|некромант | mage | acid | green | crypt |
mage|wizard|sorcerer|warlock|arcan|enchanter|evoker|illusion|abjurer|conjurer|diviner|transmuter|xenomancer|seer|magewright|blastseeker|gloom weaver|маг\\b|волшебн|колдун|чарод | mage | arcane | violet | city |
druid|shaman|witch|друид|шаман|ведьм | mage | fey | green | forest | 
cult|fanatic|gruumsh|культ|фанатик | band | blood | red | crypt | race=cult
priest|acolyte|inquisitor|oracle|hierophant|жрец|жрица|послушник|священн | mage | holy | gold | crypt |
bandit|thug|gang|разбойник|бандит|громил | band | earth | amber | forest | race=human
sailor|buccaneer|shipmate|captain krux|swashbuckler|pirate|моряк|пират|дуэлянт | band | sea | amber | sea | race=pirate
guard|soldier|hoplite|veteran|peacekeeper|harmonium|archer|scout|warrior|commander|стражник|солдат|ветеран|разведчик|лучник|воин | band | gold | amber | city | race=guard
commoner|tribal|buyer|обыватель|дикар|племен | band | earth | amber | field | race=human,flag=0
berserker|gladiator|champion|warlord|barbarian|берсерк|гладиатор|чемпион|варвар | solo | blood | red | field | w=64,arm=axe,horned=1,beard=1
assassin|thief|spy|shadow|infiltrat|убийца|вор\\b|шпион | solo | shadow | red | city | race=hood,arm=dagger
knight|blackguard|doom lord|reckoner|рыцарь|чёрный страж | knight | blood | red | city |
drow|дроу|duergar|дуэргар | band | arcane | red | cave | race=elf
firbolg|goliath|фирболг|голиаф | giant | earth | amber | forest | beard=1
monk|anarch|zerth|adept|монах | solo | gold | gold | peaks | arm=none,cloak=0
""",
    "monstrosity": """
hydra|polukranos|гидр | hydra | acid | amber | swamp | heads=5
amphisbaena | hydra | poison | red | desert | heads=2
cerberus|цербер | beast | fire | red | abyss | head=wolf,heads=3,flame=1
chimera|химер | beast | fire | red | peaks | head=cat,mane=1,wings=bat,heads=3
manticore|мантикор | beast | blood | red | desert | head=cat,mane=1,wings=bat,tail=up,sting=1
sphinx|isperia|сфинкс | sphinx | gold | gold | desert |
griffon|hippogriff|roc\\b|deep crow|peryton|liondrake|aerosaur|грифон|гиппогриф|рух|перитон | bird | storm | gold | peaks | beast=1
harpy|aphemia|гарпи | bird | rose | amber | peaks | lady=1
cockatrice|кокатрис | bird | poison | red | field | crest=1
owlbear|совомедвед|совух | bird | earth | gold | forest | head=owl,beast=1
kraken|tromokratis|кракен | kraken | sea | amber | sea |
froghemoth|фрогхемот | kraken | poison | amber | swamp |
roper|piercer|darkmantle|рупер|верёвочник|пирсер | kraken | bone | red | cave | head=0
grick|carrion crawler|грик|падальщик | worm | bone | amber | cave |
purple worm|remorhaz|frost worm|wurm|megapede|червь|ремораз | worm | fire | red | desert |
tarrasque|regisaur|altisaur|gray render|gigant|тараск | rex | blood | red | city |
medusa|euryale|hythonia|медуз | medusa | acid | green | crypt |
lamia|ламия | medusa | gold | amber | desert | snake=1
naga|yuan-ti|анатема|нага|юань-ти | serpent | acid | green | crypt | arms=1
behir|basilisk|бехир|василиск | beast | poison | green | cave | head=croc,spikes=1,tail=low,w=250,h=280,hy=.62
catoblepas|gorgon|катоблепас|горгон | beast | acid | red | swamp | head=bull,horns=bull,breath=1,w=280
minotaur|минотавр | troll | blood | red | cave | head=bull,horns=bull
yeti|girallon|йети|гиральон | troll | ice | blue | ice | ape=1,shag=1
worg|winter wolf|shadow mastiff|leucrotta|guardian wolf|hound|death dog|loup|варг|зимний волк|мастиф | beast | night | red | forest | head=wolf,pack=1
displacer|tressym|fleecemane|смещающ | beast | arcane | green | forest | head=cat,tail=up
nyx-fleece | beast | holy | gold | field | head=goat,horns=ram
centaur|кентавр | rider | earth | amber | field | centaur=1
drider|arasta|драйдер | spider | arcane | red | cave | rider=1
spider|ettercap|steeder|chitine|choldrith|egg hunter|tick|паук|эттеркап | spider | poison | red | cave |
umber hulk|hook horror|ankheg|kruthik|rust monster|cave fisher|thri-kreen|gem stalker|бурый|умбровый|крюкастый|анхег|ржав|три-крин | mantis | earth | amber | cave | beak=1
bulette|булет | shark | earth | amber | field |
scarab|crab|tlincalli|краб|тлинкалли | scorp | sea | amber | desert |
gremishka|xvart|гремишк | band | arcane | violet | crypt | race=goblin
mimic|мимик | mimic | gold | red | crypt |
scavver|skyswimmer|krasis|hippocamp | shark | sea | red | astral |
tortoise|черепах | turtle | sea | amber | swamp | croc=1
draconian | band | fire | red | peaks | race=lizard
merrow|sea spawn|deep scion|мерроу | band | sea | red | sea | race=fish
sorrowsworn|strigoi|gloomstalker|meazel|skulk|banderhobb|talon beast|горест | ghost | shadow | red | crypt |
dreadnought|unspeakable|abomination|typhon | star | arcane | red | astral |
doppelganger|lazav|доппельгангер | solo | shadow | white | city | race=hood,arm=none
nagpa | mage | arcane | red | crypt | race=bird
trapper | ooze | bone | white | cave |
hamster | beast | earth | amber | astral | head=rat,size=.9
""",
    "ooze": """
cube|куб | ooze | acid | green | crypt | cube=1
black pudding|чёрн | ooze | shadow | violet | cave |
ochre|охрян | ooze | gold | amber | cave |
oblex|облекс | ooze | rose | violet | crypt | many=1
dragonblood | ooze | blood | red | cave |
""",
    "plant": """
treant|animated tree|awakened tree|wood woad|starbough|mossback|древень|древн|энт\\b | treant | acid | amber | forest | leaf=1
blight|shrub|сорняк|гниль | treant | blood | red | forest | size=.86
myconid|shrieker|violet fungus|gas spore|spore|миконид|грибок|гриб | fungus | arcane | green | cave |
shambling|corpse flower|bodytaker|курган|куча | shambler | poison | green | swamp |
vegepygmy|podling|вегепигм | band | poison | green | forest | race=goblin
""",
    "undead": """
dracolich|ghost dragon|hollow dragon|draconic shard|драколич | dragon | acid | green | crypt | skull=1,horns=back
demilich|flameskull|morte|death's head|демилич|пылающий череп | skull | acid | green | crypt |
alhoon|illithilich|vampiric mind | flayer | acid | green | crypt |
beholder|death tyrant|тиран смерти | beholder | acid | red | crypt |
lich|necrichor|velima|councilor|illmarrow|лич\\b | lich | acid | green | crypt |
skull lord|повелитель черепов | lich | fire | amber | crypt |
nosferatu|vampirate|vampire|jarad|вампир|носферату | vampire | blood | red | crypt |
mummy lord|повелитель муми | mummy | gold | red | crypt | king=1
mummy|eidolon|эидолон|мумия | mummy | gold | gold | desert |
death knight|sword wraith|grim champion|knight|рыцарь смерти | knight | ice | blue | crypt | crown=1
dullahan|всадник без | rider | fire | amber | field | nohead=1,flame=1
warhorse skeleton | beast | bone | red | crypt | head=horse
minotaur skeleton | demon | bone | red | crypt | head=bull,horns=bull,wings=0,hoof=1
bone naga|костяная нага | serpent | bone | red | crypt |
snakes | hydra | poison | red | crypt | heads=7
deathlock|oracs|jelayne|мёртвый колдун | mage | acid | green | crypt |
boneless|jiangshi|witherling|devourer|returned|пожиратель душ | horde | bone | green | crypt |
skeleton|soldier|sentry|drifter|скелет | horde | bone | red | crypt | bones=1
ogre zombie | troll | bone | green | crypt | fat=1
crawling claw|boneclaw|ползающ | troll | bone | red | crypt | hair=1,tusks=0
banshee|баньши | ghost | ice | white | forest |
will-o|блуждающ | wisp | sea | white | swamp |
hound|cockatrice | beast | bone | red | crypt | head=wolf,pack=1
hawk | bird | bone | red | crypt |
brain | brain | acid | green | crypt |
scarecrow | scarecrow | earth | amber | field |
avatar of death|reaper|gallows|nightwalker|аватара смерти|ночной ходок | mage | shadow | white | crypt |
ghost|specter|wraith|shadow|allip|poltergeist|spirit|cloud|mist|agony|призрак|привид|тень|дух\\b|мираж | ghost | ice | white | crypt | many=1
zombie|ghoul|ghast|kyuss|wight|revenant|зомби|гуль|упырь|умертв | horde | bone | green | crypt |
""",
    "object": """
suspended cauldron | hag | fire | amber | field |
""",
    "": """
дракон|dragon | dragon | fire | amber | peaks | horns=back,crest=1
гидр | hydra | acid | amber | swamp | heads=5
лич\\b | lich | acid | green | crypt |
вампир | vampire | blood | red | crypt |
зомби|мертвец|нежить | horde | bone | green | crypt |
скелет | horde | bone | red | crypt | bones=1
призрак|привидени|дух\\b | ghost | ice | white | crypt | many=1
демон|дьявол|исчади | demon | fire | amber | abyss |
гоблин | band | fire | amber | forest | race=goblin
\\bорк | band | blood | red | field | race=orc
волк | beast | night | amber | forest | head=wolf,pack=1
медвед | beast | earth | amber | forest | head=bear,w=240
паук|паучих | spider | poison | red | cave |
змея|змей | serpent | poison | green | swamp |
рыцарь | knight | blood | red | city |
маг\\b|волшебник|колдун|чародей | mage | arcane | violet | city |
разбойник|бандит|наёмник | band | earth | amber | forest | race=human
стражник|солдат|гвардеец | band | gold | amber | city | race=guard
культист | band | blood | red | crypt | race=cult
пират|моряк | band | sea | amber | sea | race=pirate
ведьма|карга | hag | acid | green | swamp |
голем | golem | earth | amber | crypt |
великан|гигант | giant | bone | amber | peaks | beard=1
тролл | troll | poison | amber | swamp | hair=1
кракен|осьминог | kraken | sea | amber | sea |
ангел | angel | holy | gold | sky |
элементал | storm | storm | white | sky |
мимик|сундук | mimic | gold | red | crypt |
""",
}
DEFAULT = {"aberration": "star | arcane | violet | astral |", "beast": "beast | earth | amber | field | head=wolf", "celestial": "angel | holy | gold | sky |", "construct": "golem | fire | amber | crypt | iron=1",
           "dragon": "dragon | fire | amber | peaks | horns=back,crest=1", "elemental": "storm | storm | white | sky |", "fey": "fey | fey | green | forest |", "fiend": "demon | fire | amber | abyss |",
           "giant": "giant | earth | amber | peaks | hair=1", "humanoid": "solo | shadow | amber | city | race=human,hair=1", "monstrosity": "rex | earth | red | cave |", "ooze": "ooze | acid | green | cave |",
           "plant": "shambler | poison | green | forest |", "undead": "ghost | bone | white | crypt |", "object": "engine | earth | amber | field |"}
KIN = [("орк", "band | blood | red | field | race=orc"), ("дварф", "solo | earth | amber | cave | race=dwarf,beard=1,arm=hammer,w=64,h=.9,hs=1.2"), ("гном", "solo | gold | amber | city | race=human,hat=1,beard=1,arm=staff,h=.8,hs=1.3"),
       ("эльф", "solo | fey | green | forest | race=elf,arm=bow,hair=1"), ("тифлинг", "solo | blood | red | city | race=human,horned=1"), ("волшебник", "mage | arcane | violet | city |"), ("колдун", "mage | arcane | violet | city |"), ("чародей", "mage | arcane | violet | city |"),
       ("жрец", "mage | holy | gold | crypt |"), ("друид", "mage | fey | green | forest |"), ("полурослик", "solo | earth | amber | field | race=human,hair=1,h=.8,hs=1.2,arm=dagger"), ("паладин", "knight | holy | gold | city | horned=0")]

# безымянным облик по умолчанию меняется от имени к имени, чтобы они не были на одно лицо
VARY = {"demon": ["horns=ram", "horns=up", "horns=back", "head=goat,horns=ram", "horns=bull,wings=0,hoof=1", "horns=up,flame=1"],
        "solo": ["race=human,hair=1,arm=sword", "race=hood,arm=dagger", "race=human,hat=1,arm=staff,robe=1", "race=human,hair=1,arm=bow", "race=human,beard=1,arm=axe,w=58", "race=human,tri=1,arm=sword", "race=hood,arm=staff,robe=1", "race=human,plume=1,arm=spear,shield=2"],
        "ghost": ["many=1", "", "many=1"], "ooze": ["", "many=1"], "angel": ["", "wings4=1", "hood=1"]}

# виды для выбора рукой на пульте: облик, имя, с чем рисовать по умолчанию
LOOKS = [
    ("Звери", [("beast", "Волчья стая", "head=wolf,pack=1"), ("beast", "Медведь", "head=bear,w=240"), ("beast", "Кабан", "head=boar,tusks=tusk"), ("beast", "Лев", "head=cat,mane=1"), ("beast", "Пантера", "head=cat,tail=up"), ("beast", "Бык", "head=bull,horns=bull,breath=1,w=280"),
               ("beast", "Олень", "head=stag,horns=antler"), ("beast", "Конь", "head=horse"), ("beast", "Крыса", "head=rat,tail=low"), ("beast", "Горный баран", "head=goat,horns=ram"), ("beast", "Крокодил", "head=croc,w=260,h=260,hy=.62"), ("beast", "Жаба", "head=toad,w=270,h=300,hy=.62"),
               ("beast", "Слон", "head=elephant,w=250,h=420"), ("bird", "Хищная птица", ""), ("bird", "Сова", "head=owl"), ("rex", "Тираннозавр", ""), ("longneck", "Длинная шея", "sea=1,fin=1"), ("shark", "Пасть из воды", ""), ("turtle", "Черепаха-дракон", "")]),
    ("Чудовища", [("dragon", "Дракон", "horns=back,crest=1"), ("dragon", "Дракон-череп", "skull=1"), ("hydra", "Гидра", "heads=5"), ("serpent", "Змея", ""), ("serpent", "Нага", "arms=1,crown=1"), ("beholder", "Бехолдер", ""), ("kraken", "Кракен", ""), ("kraken", "Одни щупальца", "head=0"), ("worm", "Червь", ""),
                  ("spider", "Паук", ""), ("spider", "Наездница на пауке", "rider=1"), ("scorp", "Скорпион", ""), ("scorp", "Панцирь с клешнями", "shell=1,tail=0"), ("mantis", "Серпы вместо рук", "beak=1"), ("sphinx", "Сфинкс", ""), ("medusa", "Горгона", ""), ("mimic", "Мимик", ""), ("ooze", "Слизь", ""), ("ooze", "Слизь с глазами", "many=1"), ("ooze", "Куб", "cube=1"),
                  ("swarm", "Рой насекомых", "kind=bug"), ("swarm", "Летучие мыши", "kind=bat"), ("beast", "Цербер", "head=wolf,heads=3,flame=1")]),
    ("Великаны и громилы", [("giant", "Великан", "beard=1"), ("giant", "Великан в огне", "beard=1,flame=1"), ("giant", "Грозовой великан", "beard=1,crown=1,storm=1"), ("giant", "Циклоп", "one=1,hair=1"), ("giant", "Две головы", "heads=2,hair=1"), ("troll", "Тролль", "hair=1"), ("troll", "Огр", "fat=1"), ("troll", "Оборотень", "head=wolf"), ("troll", "Минотавр", "head=bull,horns=bull"), ("troll", "Снежный человек", "ape=1,shag=1")]),
    ("Нежить", [("lich", "Лич", ""), ("horde", "Толпа мертвецов", ""), ("horde", "Скелеты", "bones=1"), ("ghost", "Призрак", "many=1"), ("vampire", "Вампир", ""), ("vampire", "Вампирша", "lady=1"), ("mummy", "Мумия", ""), ("mummy", "Царь-мумия", "king=1"), ("skull", "Пылающий череп", ""), ("knight", "Рыцарь смерти", "crown=1"), ("rider", "Всадник без головы", "nohead=1,flame=1")]),
    ("Исчадия и небожители", [("demon", "Демон в огне", "flame=1"), ("demon", "Демон", "horns=ram"), ("demon", "Демон с бычьей головой", "head=bull,horns=bull,wings=0,hoof=1"), ("imp", "Бес", ""), ("rider", "Огненный конь", "steed=1,flame=1"), ("angel", "Ангел", ""), ("star", "Порождение звёзд", ""), ("flayer", "Иллитид", ""), ("brain", "Мозг", "big=1")]),
    ("Люди и народы", [("band", "Разбойники", "race=human"), ("band", "Стража", "race=guard"), ("band", "Культ", "race=cult"), ("band", "Пираты", "race=pirate"), ("band", "Гоблины", "race=goblin"), ("band", "Орки", "race=orc"), ("band", "Хобгоблины", "race=hobgoblin"), ("band", "Гноллы", "race=gnoll"), ("band", "Кобольды", "race=kobold"), ("band", "Людоящеры", "race=lizard"), ("band", "Дварфы", "race=dwarf"), ("band", "Эльфы", "race=elf"), ("band", "Морской народ", "race=fish"),
                       ("solo", "Человек в капюшоне", "race=hood,arm=dagger"), ("solo", "Воин", "horned=1,beard=1,arm=axe,w=64"), ("mage", "Маг", ""), ("knight", "Рыцарь", "horned=0"), ("hag", "Ведьма", ""), ("rider", "Кентавр", "centaur=1")]),
    ("Стихии, чары, механизмы", [("flame", "Пламя", ""), ("storm", "Вихрь", ""), ("wave", "Волна", ""), ("golem", "Каменный голем", ""), ("golem", "Железный голем", "iron=1"), ("treant", "Древень", "leaf=1"), ("treant", "Мёртвое дерево", ""), ("shambler", "Болотная куча", ""), ("fungus", "Грибы", ""), ("fey", "Владыка фей", "crown=1"), ("fey", "Фея", "wings=1,horns=none"), ("wisp", "Огоньки", ""),
                                 ("cog", "Модрон", "shape=cube"), ("blades", "Летающие мечи", ""), ("scarecrow", "Пугало", ""), ("engine", "Осадная машина", ""), ("eyes", "Глаза в темноте", "")]),
]


def _opts(text):
    out = {}
    for part in filter(None, (p.strip() for p in text.split(","))):
        k, _, v = part.partition("=")
        out[k] = float(v) if re.fullmatch(r"-?\d*\.\d+", v) else int(v) if re.fullmatch(r"-?\d+", v) else v
    return out


def _look(text):
    look, hue, eye, place, opts = ([c.strip() for c in text.split("|")] + [""] * 5)[:5]
    return {"look": look, "hue": hue, "eye": eye, "place": place, "opt": _opts(opts)}


def _rows(text):
    for line in text.strip().splitlines():
        words, look = re.split(r"\s+\|\s+", line.strip(), maxsplit=1)
        yield re.compile(words.replace("\\\\", "\\"), re.I), _look(look)


TABLE = {kind: list(_rows(text)) for kind, text in RULES.items()}


def place_of(monster):
    env = monster.get("env") or ""
    env = " ".join(env) if isinstance(env, (list, tuple)) else str(env)
    return next((place for word, place in ENV if word in env.lower()), "")


def look_of(monster):
    """Облик существа: {look, hue, eye, place, opt}. Всегда что-то вернёт — в крайнем случае глаза в темноте."""
    names = f"{monster.get('en') or ''} | {monster.get('name') or ''}"
    kind = monster.get("type_key") or ""
    found = next((look for rows in (TABLE.get(kind, []), TABLE[""]) for words, look in rows if words.search(names)), None)
    if not found and kind == "humanoid":
        found = next((_look(look) for word, look in KIN if word in (monster.get("type") or "").lower()), None)
    out = found or (_look(DEFAULT[kind]) if kind in DEFAULT else _look("eyes | shadow | amber | cave |"))
    out = {**out, "opt": dict(out["opt"])}
    if not found and out["look"] in VARY:
        rows = VARY[out["look"]]
        out["opt"] = _opts(rows[sum(names.encode()) % len(rows)])
    if kind == "dragon" and out["look"] == "dragon" and "size" not in out["opt"]:
        en = (monster.get("en") or "").lower()
        out["opt"].update({"young": 1, "size": .74} if "wyrmling" in en else {"young": 1, "size": .9} if "young" in en else {"size": 1.05} if re.search("ancient|greatwyrm|aspect", en) else {})
    out["place"] = out["place"] or place_of(monster) or "field"
    return out


def chosen(index, base=None):
    """Облик, который Мастер выбрал рукой: «раздел.строка» из LOOKS; свет, глаза и место — от существа или по умолчанию."""
    try:
        group, row = (int(x) for x in str(index).split("."))
        look, _, opts = LOOKS[group][1][row]
    except (ValueError, IndexError):
        return None
    base = base or {}
    return {"look": look, "hue": base.get("hue") or "shadow", "eye": base.get("eye") or "amber", "place": base.get("place") or "field", "opt": _opts(opts)}
