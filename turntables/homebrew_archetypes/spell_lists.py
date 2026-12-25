"""Списки homebrew-заклинаний для архетипов (static/spells/hb-*.json, сверено с dnd.su 24.12.2026).

У самих заклинаний классов нет: их учит только тот, чей архетип их открывает, или получает в дар от Мастера. {круг: [англ. названия]}.
"""

SANGROMANCY = {1: ["Crimson lash", "Consumption", "Blood rush"], 2: ["Theft of vitae", "Sanguine shield", "Wilting smite", "Sense lifeblood"],
               3: ["Sanguine poppet", "Blood bond", "Reanimate"], 4: ["Circle of scarlet", "Dark sacrament"], 5: ["Mortality"], 6: ["Heartseeker"],
               8: ["Red rain", "Creeping death"], 9: ["Steal immortality"]}
CHAOS = {1: ["Ill-fated Word", "Undermine Armor", "Auspicious Warning"], 2: ["Frenzied Bolt", "Bad Timing", "Shifting the Odds", "Chaotic Vitality"],
         3: ["Surge Dampener", "Calm of the Storm", "Entropic Damage Field"], 4: ["Wild Shield", "Fluctuating Alignment", "Chaotic Form"],
         5: ["Mass Surge Dampener"], 6: ["Chaotic World"], 7: ["Uncontrollable Transformation"]}
ANGELIC = {0: ["Benediction"], 1: ["Angelic Guardian"], 2: ["Blessed Halo"], 3: ["Blade of Wrath"], 4: ["Deva's Wings"], 5: ["Blazing Chariot"],
           6: ["Heavenly Crown"], 7: ["Seal of Sanctuary"], 8: ["Quintessence"], 9: ["Greater Seal of Sanctuary"]}
ELVEN = {1: ["Guest of Honor", "Extract Foyson"], 2: ["Vine Trestle", "Shadows Brought to Light", "Heartache", "Clearing the Field", "Black Swan Storm"],
         3: ["Song of the Forest"], 4: ["Shadowy Retribution"], 5: ["Tongue Tied"], 6: ["Encroaching Shadows"], 7: ["Celebration"],
         8: ["Desolation", "Harsh Light of Summer's Glare", "Bloom"], 9: ["Cosmic Alignment", "Afflict Line"]}
LEY = {1: ["Land Bond"], 2: ["Ley Disruption"], 3: ["Ley Energy Bolt", "Ley Sense"], 4: ["Ray of Life Suppression"],
       5: ["Amplify Ley Field", "Energy Absorption", "Lesser ley Pulse", "Ley Leech"], 6: ["Ley Whip"], 7: ["Greater Ley Pulse", "Volley Shield"],
       8: ["Disruptive Aura"], 9: ["Ley Storm", "Ley Surge"]}
DRAGON = {0: ["Dragon Roar"], 1: ["Converse with Dragon", "Draconic Smite", "Kobold's Fury"], 2: ["Detect Dragons", "Enhance Greed", "Lair Sense", "Shade"],
          3: ["Catch the Breath", "Phantom Dragon"], 4: ["Raid the Lair", "Scale Rot"], 5: ["Claws of the Earth Dragon", "Dragon Breath"],
          7: ["Legend Killer"], 8: ["Deadly Sting"]}
RINGS = {0: ["Hoarfrost"], 1: ["Circle of Wind", "Ringstrike"], 2: ["Bitter Chains", "Reverberate"], 3: ["Innocuous Aspect"], 4: ["Spinning Axes"],
         5: ["Curse Ring"], 6: ["Enchant Ring"], 7: ["Ringward"], 8: ["Create Ring Servant"], 9: ["Circle of Devastation"]}
CLOCKWORK = {0: ["Fist of Iron", "Tick Stop"],
             1: ["Analyze Device", "Animate Construct", "Armored Heart", "Armored Shell", "Find the Flaw", "Pendulum", "Gear Shield", "Machine's Load", "Tireless", "Machine Speech"],
             2: ["Heartstop", "Repair Metal", "Spin", "Lock Armor", "Winding Key", "Gear Barrage"], 3: ["Thousand Darts", "Overclock"],
             4: ["Write Memory", "Steam Blast", "Absolute Command", "Read Memory", "Grinding Gears", "Gremlins"],
             5: ["Mechanical Union", "Mass Repair Metal", "Imbue Spell"], 6: ["Powerful Throwing", "Robe of Shards"], 7: ["Timeless Engine", "Hellforging"],
             8: ["Power Word Restore", "Move the Cosmic Wheel", "Steam Whistle", "Machine Sacrifice", "Time Jump"], 9: ["Time in a Bottle"]}
STARS = {0: ["Starburst", "Shadow Bite", "Shadow Blindness", "Silhouette"], 1: ["Cloak of Shadow", "Guiding Star", "Shadow Hands"], 2: ["Orb of light", "Slither"],
         3: ["Compelling Fate", "Shadow Trove", "Shield of Star and Shadow"], 4: ["Black Hand", "Flickering Fate"], 5: ["Starfall (Midgard)"], 6: ["Black Well"],
         7: ["Last Rays of the Dying Sun", "Icy Grasp of the Void", "Starry Vision"], 8: ["Summon Star"], 9: ["Star's Heart"]}
# маг стихий: созвучное его стихии
AIR = {0: ["Wind Lash"], 1: ["Wind Tunnel"], 2: ["Rolling Thunder"]}
EARTH = {0: ["Pummelstone"], 3: ["Jeweled Fissure"], 4: ["Earthskimmer"], 6: ["Entomb"], 8: ["Caustic Torrent"]}
FIRE = {2: ["Fire Darts"], 4: ["Flame Wave"], 9: ["Pyroclasm"]}
WATER = {1: ["Tidal Barrier"], 3: ["Frozen Razors", "Riptide"], 5: ["Biting Frost", "Acid Rain"], 6: ["Drown"]}
# колдун: расширенный список и отдельный список «колдуна бога-машины»
MACHINE = {0: ["Fist of Iron"], 1: ["Pendulum", "Tireless", "Armored Heart", "Armored Shell", "Find the Flaw", "Gear Shield", "Machine's Load"],
           2: ["Lock Armor", "Winding Key", "Heartstop", "Spin", "Gear Barrage"], 3: ["Protection from Energy", "Thousand Darts"],
           4: ["Fabricate", "Steam Blast", "Gremlins", "Grinding Gears"], 5: ["Animate Objects", "Mechanical Union"], 6: ["Powerful Throwing", "Robe of Shards"], 8: ["Steam Whistle"]}
LIGHT_EATER = {1: ["Cloying Darkness", "Bane"], 2: ["Blindness/Deafness", "Dark Path"], 3: ["Fear", "Legion"], 4: ["Night Terrors", "Shadow Monsters"],
               5: ["Dark Dementing", "Shadow Realm Gateway"]}
VOID = {1: ["Feather Fall", "Gravity Leap"], 2: ["Gravity Storm", "Pressure Cage"], 3: ["Astral Barrage", "Radiant Slaughter"], 4: ["Fling", "Gravity Barrier"],
        5: ["Telekinesis", "Starfall"]}


def opens(table):
    """Список открыт для выбора: конструктор, повышение уровня, книга волшебника."""
    return {"expanded": {k: list(v) for k, v in table.items()}}
