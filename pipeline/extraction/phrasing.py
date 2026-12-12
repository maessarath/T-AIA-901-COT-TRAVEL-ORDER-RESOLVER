"""Briques de phrases du générateur compositionnel (anglais = langue pivot, français = évaluation de l'école).

Une phrase est assemblée à partir de briques : formule de départ, formule d'arrivée, étape, début de phrase,
proposition autonome, forme télégraphique. Chaque liste a :
    core   formules de base, présentes dans tous les jeux (« from X », « to X », « de X », « à X ») ;
    other  formules réparties entre entraînement (70 %), validation (15 %) et test (15 %) par un tirage fixe.
Le test contient donc des formulations que le modèle n'a jamais vues, et la validation aussi : le choix de la
meilleure époque mesure la généralisation, pas la mémoire.

Espaces réservés : {D} départ, {A} destination, {V} étape, {X} lieu hors trajet, {N} lieu nié,
{P} prénom, {T} moment.
"""
from __future__ import annotations

import random

EN = {
    "dep_adj": {
        "core": ["from {D}"],
        "other": ["leaving from {D}", "departing from {D}", "out of {D}", "starting from {D}", "starting in {D}",
                  "coming from {D}", "setting off from {D}", "leaving {D}", "departing {D}", "with departure from {D}",
                  "all the way from {D}", "right from {D}", "from the city of {D}", "from downtown {D}",
                  "from the {D} bus station", "since {D}", "at the departure of {D}", "starting {D}"],
    },
    "arr_adj": {
        "core": ["to {A}"],
        "other": ["for {A}", "towards {A}", "heading to {A}", "bound for {A}", "into {A}", "as far as {A}",
                  "and arrive in {A}", "arriving in {A}", "with arrival in {A}", "going to {A}", "down to {A}",
                  "up to {A}", "to the city of {A}", "over to {A}", "and end up in {A}"],
    },
    "via_adj": {
        "core": ["via {V}"],
        "other": ["through {V}", "passing through {V}", "with a stop in {V}", "stopping in {V}", "by way of {V}",
                  "with a stopover in {V}", "going through {V}", "and stop at {V} on the way",
                  "via {V} and {V2}", "through {V}, {V2} and {V3}", "with stops in {V} and {V2}",
                  "passing through {V} then {V2}", "stopping in {V}, then in {V2}", "by way of {V} and {V2}"],
    },
    "lead": {
        "core": ["I want to go", "How can I get"],
        "other": ["I would like to travel", "Is there a bus", "Is there a train", "Book me a ticket", "I need a ride",
                  "What's the best way to go", "Find me a route", "Show me the trains", "I'm looking for a bus",
                  "Could you tell me how to get", "Can I travel", "What time is the next bus",
                  "How long does it take to go", "How much is a ticket", "Help me go", "I'd like a one-way ticket",
                  "We need two tickets", "Is there a shared taxi", "I have to travel", "My son needs to go",
                  "Please find me a seat", "Can you book me a trip", "Which bus goes", "I am planning to go",
                  "Tell me how to travel", "Are there any trains", "I wanna go", "I must travel",
                  "Me I want to go", "Please I beg you, I want to go", "I want to take a moto-taxi", "Is there a bush taxi"],
    },
    "dep_clause": {
        "core": ["I'm in {D}", "I leave from {D}"],
        "other": ["I am currently in {D}", "we are in {D}", "I live in {D}", "I'm at {D}", "I'm stuck in {D}",
                  "I am now in {D}", "I'm based in {D}", "my starting point is {D}", "departure is {D}",
                  "I'm leaving {D}", "we start in {D}", "I'm staying in {D}", "I'm currently at {D}",
                  "right now I'm in {D}", "I'll be leaving from {D}", "my trip starts in {D}", "I am in {D} at the moment",
                  "I dey {D}", "I am on {D}", "me I am in {D}", "I'm here in {D}"],
    },
    "arr_clause": {
        "core": ["I want to go to {A}", "take me to {A}"],
        "other": ["I need to get to {A}", "I'd like to reach {A}", "I have to be in {A}", "I'm heading to {A}",
                  "my destination is {A}", "I must arrive in {A}", "get me to {A}", "I want to visit {A}",
                  "I'm going to {A}", "how do I get to {A}", "what's the way to {A}", "I'd like to travel to {A}",
                  "we would like to arrive in {A}", "I must go to {A}", "I need to reach {A}", "I'm trying to get to {A}",
                  "I have a meeting in {A}", "I want to join my family in {A}", "I need to be in {A}",
                  "I wan go {A}", "abeg carry me go {A}", "how I fit reach {A}", "I go {A}", "I want to go up to {A}",
                  "I'm going down to {A}", "I'm going back to the village in {A}"],
    },
    "tele": {
        "core": ["{D} to {A}", "{D} {A}"],
        "other": ["{D} -> {A}", "{D} - {A}", "{D}/{A}", "{A} from {D}", "Ticket {D} {A}", "Route {D} {A}",
                  "{D} => {A}", "From {D}: {A}", "{D} → {A}", "Trip {D} {A}", "Departure {D}, destination {A}",
                  "{D} {V} {A}", "{D} to {A} via {V}", "{A}, from {D}", "Bus {D} {A}", "Origin {D}, arrival {A}",
                  "Bus of {D} to {A}", "{D}-{A} how much?"],
    },
    "single_arr": {
        "core": ["I want to go to {A}"],
        "other": ["I need to get to {A} {T}", "Which bus goes to {A}?", "Take me to {A} please",
                  "How do I get to {A}?", "Is there a train to {A} {T}?", "I'm heading to {A}"],
    },
    "single_dep": {
        "core": ["I am leaving from {D} {T}"],
        "other": ["Is there a bus leaving {D} {T}?", "I'm in {D}, where can I go?", "I'm leaving {D} {T}",
                  "What leaves from {D} {T}?"],
    },
    "special": {
        "core": [],
        "other": [
            "Round trip {D} {A} {T}.", "I want to go to {A} and come back to {D} on Sunday.",
            "I want to go to {N}, sorry, I mean {A}, from {D}.", "Not to {N} but to {A}, I'm leaving from {D}.",
            "I'm originally from {X} but I live in {D} now, how do I get to {A}?",
            "My mother lives in {X}. I need to go from {D} to {A} {T}.", "I want to travel from {D} to {A} avoiding {X}.",
            "How far is {A} from {D}?", "First I go from {D} to {V}, then to {A}.",
            "Hello, I am {P}. I am in {D} right now. I need to be in {A} {T}. Thanks, {P}",
            "Actually not {N}, I want to go to {A} from {D}.", "My cousin is in {X}, but I travel from {D} to {A}.",
            "Hi, I'm stuck in {D}, any way to get to {A} {T}? Regards, {P}", "Return ticket {D} {A}.",
            "I want to go from {D} to {A}, not {N}.", "Between {D} and {A}, what is the fastest bus?",
            "{D}, {V} and then {A}.", "I was born in {X}, but today I go from {D} to {A}.",
            "Change of plan: no longer {N}, I go to {A} from {D}.", "From {D} I want to go to {A} and back.",
            "I visited {X} last week, now I want to go from {D} to {A}.",
            "Dear sir, I will travel {T} from {D} to {A} with {P}. Best regards.",
            "I'm going to {A} but passing through {V} and {V2}.", "First {V}, then {V2}, and finally {A}, starting from {D}.",
            "From {D} I go to {V}, then {V2}, then {A}.", "Take me to {A}, I want to stop in {V} and {V2} on the way.",
            "Route {D} {V} {V2} {A}.", "I leave {D}, I pass by {V} and {V2}, and I end in {A}.",
            "I want to reach {A} via {V} and {V2}, not via {X}.",
            "I wan go {A}, I dey {D}.", "Abeg how I fit reach {A} from {D}?", "I am from {X} but I live in {D}, I go to {A}.",
            "I go to {P}'s house in {A}, I leave {D} tonight.",
        ],
    },
}

FR = {
    "dep_adj": {
        "core": ["de {D}"],
        "other": ["depuis {D}", "en partant de {D}", "au départ de {D}", "à partir de {D}", "en venant de {D}",
                  "de la ville de {D}", "en quittant {D}", "de la gare de {D}", "du centre de {D}"],
    },
    "arr_adj": {
        "core": ["à {A}"],
        "other": ["vers {A}", "pour {A}", "jusqu'à {A}", "en direction de {A}", "et arriver à {A}",
                  "avec arrivée à {A}", "direction {A}", "à destination de {A}"],
    },
    "via_adj": {
        "core": ["via {V}"],
        "other": ["en passant par {V}", "par {V}", "avec un arrêt à {V}", "avec une escale à {V}",
                  "en passant par {V} et {V2}", "via {V}, {V2} et {V3}", "avec des arrêts à {V} et {V2}",
                  "en passant par {V} puis {V2}", "par {V} et par {V2}"],
    },
    "lead": {
        "core": ["Je veux aller", "Comment aller"],
        "other": ["Je voudrais voyager", "Y a-t-il un bus", "Y a-t-il un train", "Réservez-moi un billet",
                  "Quel est le meilleur trajet", "Trouvez-moi un trajet", "Je cherche un car", "Comment me rendre",
                  "Pouvez-vous me dire comment aller", "Combien coûte un billet", "Il me faut un taxi",
                  "Je dois me rendre", "À quelle heure part le bus", "Combien de temps pour aller",
                  "Un aller simple", "Je voudrais un billet", "Mon frère veut aller", "On doit voyager",
                  "Je veux prendre un zem", "Je cherche un taxi-brousse", "Il y a car", "Combien pour aller",
                  "Moi je veux aller", "Je veux prendre le bus"],
    },
    "dep_clause": {
        "core": ["je suis à {D}", "je pars de {D}"],
        "other": ["je me trouve à {D}", "nous sommes à {D}", "j'habite à {D}", "je quitte {D}", "je vis à {D}",
                  "je suis actuellement à {D}", "mon point de départ est {D}", "je suis bloqué à {D}",
                  "je loge à {D}", "je suis sur {D}", "je suis ici à {D}", "on est à {D}", "moi je suis à {D}"],
    },
    "arr_clause": {
        "core": ["je veux aller à {A}", "emmenez-moi à {A}"],
        "other": ["je dois être à {A}", "je voudrais rejoindre {A}", "je descends à {A}", "ma destination est {A}",
                  "je vais à {A}", "comment aller à {A}", "je dois me rendre à {A}", "nous voudrions arriver à {A}",
                  "je rentre à {A}", "j'ai rendez-vous à {A}", "je dois rejoindre ma famille à {A}",
                  "je monte sur {A}", "je descends sur {A}", "je rentre au village à {A}", "je vais voir mes parents à {A}",
                  "je veux aller vers {A}"],
    },
    "tele": {
        "core": ["{D} {A}", "de {D} à {A}"],
        "other": ["{D} -> {A}", "{D} - {A}", "{A} depuis {D}", "Billet {D} {A}", "Trajet {D} {A}",
                  "Départ {D}, arrivée {A}", "{D} → {A}", "{D} {V} {A}", "{A}, au départ de {D}",
                  "{D}-{A} combien ?", "Zem {D} {A}"],
    },
    "single_arr": {
        "core": ["Je veux aller à {A}"],
        "other": ["Je dois être à {A} {T}", "Quel bus va à {A} ?", "Emmenez-moi à {A}", "Comment aller à {A} ?"],
    },
    "single_dep": {
        "core": ["Je pars de {D} {T}"],
        "other": ["Y a-t-il un bus au départ de {D} {T} ?", "Je quitte {D} {T}"],
    },
    "special": {
        "core": [],
        "other": [
            "Aller-retour {D} {A} {T}.", "Je veux aller à {N}, pardon, à {A}, depuis {D}.",
            "Pas à {N} mais à {A}, je pars de {D}.", "Je suis originaire de {X} mais j'habite à {D}, comment aller à {A} ?",
            "Je veux aller de {D} à {A} en évitant {X}.", "Quelle distance entre {D} et {A} ?",
            "D'abord de {D} à {V}, puis jusqu'à {A}.", "Non pas {N}, je veux aller à {A} depuis {D}.",
            "Ma sœur vit à {X}, mais je voyage de {D} à {A}.", "Combien de temps pour aller de {D} à {A} ?",
            "A quelle heure il y a-t-il des trains vers {A} en partant de {D} ?",
            "Je vais à {A} et je reviens à {D} dimanche.", "Bonjour, je suis {P}, je suis à {D} et je dois aller à {A} {T}. Merci.",
            "Changement de programme : plus {N}, je vais à {A} depuis {D}.",
            "Je vais à {A} mais en passant par {V}.", "Je vais à {A} mais en passant par {V} et {V2}.",
            "D'abord {V}, puis {V2}, et enfin {A}, au départ de {D}.", "De {D}, je vais à {V}, puis à {V2}, puis à {A}.",
            "Trajet {D} {V} {V2} {A}.", "Je quitte {D}, je passe par {V} et {V2}, et j'arrive à {A}.",
            "Je veux rejoindre {A} par {V} et {V2}, sans passer par {X}.",
            "Je quitte {D} ce soir pour aller voir ma mère à {A}.", "Je suis de {X} mais je vis à {D}, je vais à {A}.",
            "Chez {P} à {A}, je pars de {D}.", "Je vais au village, à {A}, depuis {D}.",
            "Je monte sur {A} demain, je suis sur {D}.",
        ],
    },
}

# Phrases sans aucun lieu : mots courants après « from / to », « de / à » (exemple du sujet).
NEG = {
    "en": ["I want to go from the office to home {T}.", "How do I get from work to the market?",
           "Take me from the kitchen to the garden.", "I want to go to bed.", "I need to go to the hospital {T}.",
           "Can you book a table for two {T}?", "From now on I will take the bus.", "Is the train to the airport late?",
           "I go from my room to the shop.", "What time is it?", "I want to go from the computer to the fridge.",
           "How do I get from school to the stadium {T}?", "Take me to the beach please.",
           "Is there coffee from the machine?", "I want to go home.", "Take me to the station, please.",
           "From time to time I travel to see my family.", "I need to go back to work {T}."],
    "fr": ["Je veux aller du bureau à la maison {T}.", "Comment aller de la gare au marché ?",
           "Je dois aller chez le médecin {T}.", "Je veux aller au lit.", "Réserve une table pour deux {T}.",
           "De la cuisine au salon, s'il te plaît.", "Je vais de ma chambre à la boutique.", "Quelle heure est-il ?",
           "Je veux aller de l'ordinateur au frigo.", "Comment aller de l'école au stade {T} ?",
           "Emmène-moi à la plage.", "Je pars du travail {T}.", "Je veux rentrer à la maison.",
           "De temps en temps je vais voir ma famille.", "Emmenez-moi à la gare, s'il vous plaît."],
}

CONNECT = {"en": [", ", ". ", " and ", ", so ", " but "], "fr": [", ", ". ", " et ", ", donc ", " mais "]}
SUFFIX = {"en": ["", "", "", " please", ", thanks", " by bus", " by train", " with my friend {P}", " {T}"],
          "fr": ["", "", "", " s'il vous plaît", ", merci", " en bus", " avec mon ami {P}", " {T}"]}
QUESTION_LEADS = ("how", "is ", "are ", "what", "could", "can", "which", "y a", "comment", "quel", "à quelle", "combien", "pouvez")


def split_lists(table: dict, seed: int) -> dict[str, dict[str, list[str]]]:
    """{split: {brique: [formules]}} : core dans les trois jeux, other réparti 70 / 15 / 15."""
    out = {"train": {}, "dev": {}, "test": {}}
    rng = random.Random(seed)
    for brick, parts in table.items():
        other = sorted(parts["other"])
        rng.shuffle(other)
        n = len(other)
        n_dev = max(1, round(0.15 * n)) if n >= 4 else 0
        n_test = max(1, round(0.15 * n)) if n >= 4 else 0
        chunks = {"dev": other[:n_dev], "test": other[n_dev:n_dev + n_test], "train": other[n_dev + n_test:]}
        for split in out:
            out[split][brick] = parts["core"] + chunks[split]
    return out


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:] if text and text[0] != "{" else text


def compose(bricks: dict[str, list[str]], lang: str, rng: random.Random) -> str:
    """Une phrase « à trous » ({D}, {A}…) tirée des briques d'un jeu."""
    r = rng.random()
    if r < 0.38:  # début + départ + arrivée (ordre libre) + étape éventuelle
        lead = rng.choice(bricks["lead"])
        adj = [rng.choice(bricks["dep_adj"]), rng.choice(bricks["arr_adj"])]
        if rng.random() < 0.35:
            adj.reverse()
        if rng.random() < 0.08:
            adj.insert(rng.randint(1, 2), rng.choice(bricks["via_adj"]))
        body = lead + " " + " ".join(adj)
        end = "?" if lead.lower().startswith(QUESTION_LEADS) else "."
        return body + rng.choice(SUFFIX[lang]) + end
    if r < 0.60:  # deux propositions autonomes
        parts = [rng.choice(bricks["dep_clause"]), rng.choice(bricks["arr_clause"])]
        if rng.random() < 0.45:
            parts.reverse()
        sep = rng.choice(CONNECT[lang])
        second = _cap(parts[1]) if sep.strip() == "." else parts[1]
        return _cap(parts[0]) + sep + second + rng.choice(SUFFIX[lang]) + "."
    if r < 0.68:  # arrivée en proposition, départ en complément
        return _cap(rng.choice(bricks["arr_clause"])) + ", " + rng.choice(bricks["dep_adj"]) + rng.choice(SUFFIX[lang]) + "."
    if r < 0.79:
        return _cap(rng.choice(bricks["tele"])) + rng.choice(SUFFIX[lang])
    if r < 0.87:
        return _cap(rng.choice(bricks["single_arr"] if rng.random() < 0.6 else bricks["single_dep"]))
    if r < 0.95 and bricks["special"]:
        return rng.choice(bricks["special"])
    return rng.choice(bricks["neg"])

for _table, _lang in ((EN, "en"), (FR, "fr")):
    _table["neg"] = {"core": [], "other": NEG[_lang]}
