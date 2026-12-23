"""Génère le dataset de l'étape 5 · Est-ce un trajet ?

Les phrases sont en anglais (langue de translation_en.text) et n'utilisent que les villes
du référentiel data/cities_benin.csv (noms officiels et alias).

Catégories :
    trip            demandes d'itinéraire : aller d'un lieu à un autre, chemin le plus rapide ou le plus court,
                    durée du déplacement, destination seule, villes seules, étapes, tournures de traduction
    hard_negative   pas une demande d'itinéraire : villes ou vocabulaire du voyage sans demande de chemin,
                    billets, programmes et horaires, existence d'une ligne, phrases adressées à un tiers
    off_topic       négatifs : phrases hors sujet
    noise           négatifs : texte incohérent

Découpage sans fuite : les phrases du test viennent de gabarits jamais vus à l'entraînement.
Le test mesure donc la capacité à généraliser à de nouvelles formulations, pas à reconnaître un gabarit.

Usage (depuis la racine du dépôt) :
    python -m pipeline.intent.build_dataset
    python -m pipeline.intent.build_dataset --size 6000 --seed 7
    python -m pipeline.intent.build_dataset --out ../data/intent   # autre dossier de sortie

Phrases écrites à la main : placer un fichier manual.csv dans le dossier de sortie (colonnes text,label,category).
Elles sont ajoutées telles quelles, sans augmentation, et réparties entre les trois splits.
"""
from __future__ import annotations

import argparse
import csv
import random
import re
import string
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CITIES_FILE = ROOT / "data" / "cities_benin.csv"
OUT_DIR = ROOT / "data" / "intent"

# Part de chaque catégorie dans le dataset final.
MIX = {"trip": 0.50, "hard_negative": 0.32, "off_topic": 0.11, "noise": 0.07}
TEST_TEMPLATE_SHARE = 0.20   # part des gabarits de chaque type de phrase réservés au test
MIN_TRAIN_TEMPLATES = 3      # chaque type de phrase garde au moins ce nombre de gabarits à l'entraînement
VAL_SHARE = 0.15             # part des phrases restantes envoyées en validation

# --------------------------------------------------------------------------- valeurs de remplissage
TIMES = ["", "", "", "tomorrow", "tomorrow morning", "today", "tonight", "this evening",
         "this afternoon", "on Monday", "on Friday", "next week", "this weekend", "at 8 am",
         "at 6:30", "early in the morning", "as soon as possible", "on Saturday morning"]
MODES = ["bus", "bus", "taxi", "train", "minibus", "shared taxi", "car"]
PEOPLE = ["mother", "father", "sister", "brother", "aunt", "uncle", "cousin", "friend",
          "grandmother", "grandfather", "wife", "husband", "colleague"]
COUNTS = ["one", "two", "three", "a", "1", "2"]
DAYS = ["today", "tomorrow", "tonight", "on Monday", "on Friday", "this weekend", "next week"]
NAMES = ["Jean", "Koffi", "Aïcha", "Mariam", "Sèna", "Paul", "Fatou", "Rodrigue"]
# Mots qui portent le sens d'une phrase : les fautes de frappe les visent en priorité,
# pour que le modèle apprenne à décider même quand ils sont déformés.
CUE_WORDS = {"last", "year", "yesterday", "week", "month", "went", "traveled", "came", "back",
             "never", "don't", "not", "live", "lives", "born", "match", "football", "festival",
             "weather", "rain", "raining", "tomorrow", "schedule", "scheduled", "ticket", "tickets",
             "time", "departures", "station", "reach", "get", "go", "going", "travel", "route",
             "way", "fastest", "shortest", "quickest", "take", "long", "leave", "repeat", "help"}

# --------------------------------------------------------------------------- gabarits positifs
# (sous-catégorie, gabarit). Variables : {dep} {dst} {via} {time} {mode} {person} {n}
TRIP_TEMPLATES = [
    # départ + destination, ordre « from … to … »
    ("full", "I want to go from {dep} to {dst} {time}."),
    ("full", "I would like to travel from {dep} to {dst} {time}."),
    ("full", "How do I get from {dep} to {dst}?"),
    ("full", "What is the best way to go from {dep} to {dst}?"),
    ("full", "I need a route from {dep} to {dst}."),
    ("full", "Show me the way from {dep} to {dst}."),
    ("full", "Find me a trip from {dep} to {dst} please."),
    ("full", "Can you give me an itinerary from {dep} to {dst}?"),
    ("full", "Please take me from {dep} to {dst}."),
    ("full", "Help me plan a trip from {dep} to {dst} {time}."),
    ("full", "I have to travel from {dep} to {dst} {time}, what route should I take?"),
    ("full", "Could you tell me how to go from {dep} to {dst}?"),
    ("full", "Which road goes from {dep} to {dst}?"),
    ("full", "I'm planning to go from {dep} to {dst} {time}."),
    # destination d'abord
    ("reversed", "How can I get to {dst} from {dep}?"),
    ("reversed", "I want to go to {dst} from {dep}."),
    ("reversed", "I'm going to {dst}, I leave from {dep} {time}."),
    ("reversed", "Take me to {dst}, I am in {dep}."),
    ("reversed", "To go to {dst} from {dep}, which way should I take?"),
    ("reversed", "I need to reach {dst} {time}, starting from {dep}."),
    ("reversed", "What's the fastest way to {dst} from {dep}?"),
    ("reversed", "Going to {dst}, departure {dep}."),
    # situation + intention
    ("context", "I am in {dep} and I want to go to {dst}."),
    ("context", "I'm currently in {dep}, how can I reach {dst}?"),
    ("context", "I'd like to visit my {person} in {dst}, leaving from {dep}."),
    ("context", "My {person} is waiting for me in {dst}, how do I get there from {dep}?"),
    ("context", "I have a meeting in {dst} {time} and I'm in {dep}, how do I get there?"),
    ("context", "Starting from {dep}, I want to reach {dst}."),
    ("context", "I live in {dep} and I need to go to {dst} {time}."),
    ("context", "From {dep}, how do I go to {dst}?"),
    # villes seules / style télégraphique
    ("cities_only", "{dep} to {dst}"),
    ("cities_only", "{dep} {dst}"),
    ("cities_only", "{dep} - {dst}"),
    ("cities_only", "{dep} to {dst} {time}"),
    ("cities_only", "Route {dep} {dst}"),
    ("cities_only", "Itinerary {dep} {dst} please"),
    ("cities_only", "{dep} -> {dst}?"),
    # chemin le plus rapide ou le plus court, avec ou sans contrainte d'heure
    ("fastest", "{dep}, {dst} {time}. What is the fastest route?"),
    ("fastest", "What is the shortest path from {dep} to {dst}?"),
    ("fastest", "How can I leave {dep} for {dst} in only two hours?"),
    ("fastest", "The fastest route to get to {dst}."),
    ("fastest", "{dst}, shortest route passing through {via}."),
    ("fastest", "I'm in {dep}, what's the quickest way to reach {dst} {time}?"),
    # durée du déplacement
    ("duration", "How long does it take to go from {dep} to {dst}?"),
    ("duration", "How long will it take me to reach {dst} from {dep}?"),
    ("duration", "How much time do I need to get to {dst} if I leave from {dep}?"),
    ("duration", "How many hours from {dep} to {dst} by {mode}?"),
    ("duration", "{dep} to {dst}, how long?"),
    # lieu précis dans une ville (gare, marché) : c'est toujours une demande d'itinéraire
    ("place", "How long does it take to go to the {dst} bus station from {dep}?"),
    ("place", "What is the shortest way to the {dst} bus station?"),
    ("place", "How do I get to the central market of {dst} from {dep}?"),
    ("place", "How do I get to the {dst} bus station from {dep}?"),
    ("place", "Fastest way to the market of {dst}?"),
    # information sur une ligne suivie d'une demande de chemin : c'est la demande qui compte
    ("line_then_route", "The {mode} going to {dst} leaves {dep} at 6 pm, what is the shortest way to the {dep} station?"),
    ("line_then_route", "My {mode} to {dst} departs from {dep} {time}, how do I get to the station?"),
    ("line_then_route", "There is a {mode} to {dst} at noon, how do I get to the {dep} bus station quickly?"),
    # étapes intermédiaires (bonus « via »)
    ("via", "I want to go from {dep} to {dst} via {via}."),
    ("via", "From {dep} to {dst} passing through {via}."),
    ("via", "I'd like to travel from {dep} to {dst} with a stop in {via}."),
    ("via", "How do I get to {dst} from {dep}, going through {via}?"),
    # destination seule (l'étape 6 signalera MISSING_PLACE, mais c'est bien une demande de trajet)
    ("destination_only", "I want to go to {dst} {time}."),
    ("destination_only", "How do I get to {dst}?"),
    ("destination_only", "Take me to {dst}."),
    ("destination_only", "Directions to {dst} please."),
    ("destination_only", "I need to be in {dst} {time}, how do I get there?"),
    ("destination_only", "Which {mode} should I take to reach {dst}?"),
    # départ seul
    ("departure_only", "I need to leave {dep} {time}, can you find me a route?"),
    ("departure_only", "Leaving {dep} {time}, which road should I take?"),
    # registre familier
    ("casual", "yo how do i get to {dst} from {dep}"),
    ("casual", "need to get from {dep} to {dst} asap"),
    ("casual", "gotta go {dep} to {dst} {time}"),
    ("casual", "hey, {dep} to {dst}, how?"),
    # tournures typiques d'une traduction automatique depuis le français ou le fongbe
    ("translationese", "I want to go at {dst} since {dep}."),
    ("translationese", "I would like to make {dep}-{dst}."),
    ("translationese", "How to go to {dst} in leaving from {dep}?"),
    ("translationese", "I wish to render myself to {dst} from {dep}."),
    ("translationese", "I want to rejoin {dst} from {dep} {time}."),
    ("translationese", "Me I want to go {dst}, I am at {dep}."),
    ("translationese", "I go to {dst} from {dep}, which way?"),
    ("translationese", "Since {dep}, I want to go to {dst}."),
    ("translationese", "How to quit {dep} for {dst} in only two hours?"),
]

# --------------------------------------------------------------------------- gabarits négatifs difficiles
# Variables : {c1} {c2} (villes) {person} {mode} {time} {day} {name}
HARD_NEG_TEMPLATES = [
    # lieu de vie, origine
    ("residence", "I live in {c1}."),
    ("residence", "My family lives in {c1}."),
    ("residence", "I was born in {c1} and grew up in {c2}."),
    ("residence", "My {person} lives in {c1}."),
    ("residence", "We moved to {c1} three years ago."),
    ("residence", "I have been working in {c1} since 2019."),
    ("residence", "My {person} is from {c1}."),
    # météo
    ("weather", "What will the weather be like in {c1} tomorrow?"),
    ("weather", "Is it raining in {c1} right now?"),
    ("weather", "It is very hot in {c1} today."),
    ("weather", "What's the temperature in {c1}?"),
    # informations sur une ville
    ("city_info", "{c1} is a beautiful city."),
    ("city_info", "What is the population of {c1}?"),
    ("city_info", "{c1} is known for its big market."),
    ("city_info", "Tell me about the history of {c1}."),
    ("city_info", "Is {c1} bigger than {c2}?"),
    ("city_info", "Which department is {c1} in?"),
    ("city_info", "What language do people speak in {c1}?"),
    ("city_info", "{c1} and {c2} are two important cities in Benin."),
    # trajet passé ou raconté
    ("past_trip", "I went to {c1} last week."),
    ("past_trip", "Last year I traveled from {c1} to {c2}."),
    ("past_trip", "Yesterday my {person} came back from {c1}."),
    ("past_trip", "We drove from {c1} to {c2} last month, it was a long trip."),
    ("past_trip", "The trip from {c1} to {c2} was exhausting."),
    ("past_trip", "My {person} arrived from {c1} this morning."),
    ("past_trip", "I took the {mode} from {c1} to {c2} two days ago."),
    ("past_trip", "When I was a child, we often went to {c1}."),
    ("past_trip", "Our journey from {c1} to {c2} last weekend was great."),
    ("past_trip", "Two years ago, I moved from {c1} to {c2}."),
    ("past_trip", "The road from {c1} to {c2} was in bad shape when I drove it."),
    # refus, hypothèse, négation
    ("negation", "I don't want to go to {c1}."),
    ("negation", "I will never go back to {c1}."),
    ("negation", "I wanted to go to {c1} but I changed my mind."),
    ("negation", "Cancel my trip to {c1}, I'm staying home."),
    ("negation", "I'm not travelling to {c1} anymore."),
    ("negation", "I refuse to go to {c1}."),
    ("negation", "There is no need for me to go to {c1} anymore."),
    ("negation", "I'm staying in {c1}, I won't travel this week."),
    ("negation", "I do not plan to go from {c1} to {c2}."),
    ("negation", "Forget about going to {c1}, it's cancelled."),
    ("negation", "I would never travel from {c1} to {c2} by {mode}."),
    ("negation", "Don't book anything for {c1}, I'm not going."),
    ("negation", "I'm not going to {c1} {day}."),
    # services locaux (pas un déplacement entre villes)
    ("local_service", "What are the best hotels in {c1}?"),
    ("local_service", "Book a hotel room in {c1} for two nights."),
    ("local_service", "Where can I buy fabric in {c1}?"),
    ("local_service", "Is there a good restaurant in {c1}?"),
    ("local_service", "What is the phone number of the {c1} town hall?"),
    ("local_service", "Which pharmacy is open tonight in {c1}?"),
    ("local_service", "I work at a bank in {c1}."),
    # événements, actualité
    ("event", "The football match in {c1} starts at 5 pm."),
    ("event", "The festival in {c1} was amazing."),
    ("event", "There was a big accident on the road near {c1}."),
    ("event", "The new market in {c1} opens on Monday."),
    ("event", "Did you watch the news about {c1}?"),
    # vocabulaire du voyage sans demande
    ("travel_words", "I love traveling by {mode}."),
    ("travel_words", "The {mode} is always late."),
    ("travel_words", "My ticket was too expensive."),
    ("travel_words", "I lost my {mode} ticket."),
    ("travel_words", "Traveling is my passion."),
    ("travel_words", "The road was blocked this morning."),
    ("travel_words", "How much does a {mode} driver earn?"),
    ("travel_words", "The station is very crowded today."),
    ("travel_words", "I get carsick on long trips."),
    ("travel_words", "My {person} drives a {mode} for a living."),
    # billets : achat, paiement, réservation (le système ne vend pas de billets)
    ("ticket", "A ticket {c1} {c2} please."),
    ("ticket", "I would like two tickets for {c1}."),
    ("ticket", "Can I book a {mode} ticket from {c1} to {c2}?"),
    ("ticket", "I want to buy a ticket to {c1}."),
    ("ticket", "Can you pay a train ticket for {c1}?"),
    ("ticket", "How much is a {mode} ticket to {c1}?"),
    ("ticket", "Please pay my {mode} ticket, I'm going to {c1}."),
    # programme et horaires d'une gare, d'une ligne ou d'un aéroport (pas une demande de chemin)
    ("timetable", "What is the schedule of the {mode} going to {c1}?"),
    ("timetable", "What are the routes scheduled from the station {day}?"),
    ("timetable", "Show me the departures from the {c1} bus station."),
    ("timetable", "What time does the next {mode} to {c1} leave?"),
    ("timetable", "When does the {mode} leave {c1} for {c2}?"),
    ("timetable", "What are the departure times from {c1} to {c2}?"),
    ("timetable", "At what hour is there buses towards {c1}?"),
    ("timetable", "Is the {mode} to {c1} on time {day}?"),
    ("timetable", "What is the airport timetable {day}?"),
    ("timetable", "Give me the timetable from {c1} to {c2}."),
    ("timetable", "What time do buses run from {c1} to {c2}?"),
    ("timetable", "Departure times {c1} {c2}?"),
    ("timetable", "When is the last {mode} from {c1} to {c2} tonight?"),
    # existence d'une ligne ou information sur une ligne, sans demande de chemin
    ("line_info", "Is there a {mode} going from {c1} to {c2}?"),
    ("line_info", "Are there buses to {c1} leaving from {c2} {time}?"),
    ("line_info", "any bus {c1} {c2}??"),
    ("line_info", "The {mode} going to {c1} leaves {c2} at 8 am."),
    ("line_info", "Bus line A goes from {c1} to {c2}."),
    ("line_info", "The train to {c1} departs from {c2} every morning."),
    # phrase adressée à un tiers
    ("third_party", "{name}, here is your train ticket from {c1} to {c2}."),
    ("third_party", "{name}, here's the ticket from {c1} to {c2}. What time does the train leave?"),
    ("third_party", "Tell {name} that the {mode} to {c1} is late."),
    ("third_party", "{name}, your {mode} for {c1} leaves at noon."),
    # questions qui ressemblent à des questions de trajet, sans demande d'itinéraire
    ("question_lookalike", "Which football team plays in {c1}?"),
    ("question_lookalike", "How many people live in {c1}?"),
    ("question_lookalike", "Which hospital in {c1} is the best?"),
    ("question_lookalike", "Can you tell me about {c1}?"),
    ("question_lookalike", "Which famous people were born in {c1}?"),
    ("question_lookalike", "How old is the market of {c1}?"),
    ("question_lookalike", "Which river flows near {c1}?"),
    ("question_lookalike", "Can you show me pictures of {c1}?"),
    ("question_lookalike", "How do people celebrate the new year in {c1}?"),
    ("question_lookalike", "Which school is the best in {c1}?"),
]

# Noms de villes (ou alias) qui sont aussi des mots courants ou des prénoms.
AMBIGUOUS_WORD_SENTENCES = [
    ("word_collision", "Please save my document before closing it."),
    ("word_collision", "Don't forget to save the file."),
    ("word_collision", "How can I save money every month?"),
    ("word_collision", "Save the date for the wedding."),
    ("word_collision", "Nati is my best friend."),
    ("word_collision", "I called Nati yesterday evening."),
    ("word_collision", "Dassa is the name of my new teacher."),
    ("word_collision", "The Kingdom of Dahomey had a powerful army."),
    ("word_collision", "We studied the history of Dahomey at school."),
    ("word_collision", "Kandi is a nice name for a girl."),
]

# --------------------------------------------------------------------------- hors sujet
OFF_TOPIC = [
    "Order me a pizza.", "What time is it?", "Tell me a joke.", "How do I cook rice?",
    "Set an alarm for 7 am.", "Who won the match yesterday?", "Translate this sentence into French.",
    "What is 25 times 4?", "Play some music.", "I am hungry.", "Good morning!", "Thank you very much.",
    "How are you?", "What's your name?", "Send a message to my mother.", "Call my brother.",
    "Remind me to buy bread.", "The meeting is at ten.", "I need to pay my electricity bill.",
    "What is the capital of France?", "Can you help me with my homework?", "I like chocolate.",
    "My phone battery is low.", "Turn off the lights.", "What day is it today?",
    "How do I reset my password?", "Write a poem about the sea.", "What is machine learning?",
    "I have a headache.", "Where did I put my keys?", "How old is the universe?",
    "Show me my calendar.", "The cat is sleeping on the sofa.", "I bought new shoes.",
    "What should I eat tonight?", "Recommend me a good movie.", "How do plants grow?",
    "My computer is very slow.", "Can you speak Fongbe?", "Who are you?", "Open the window.",
    "I finished my exams.", "Happy birthday!", "How much is a kilo of tomatoes?",
    "Explain the rules of football.", "I need a new job.", "What is the meaning of life?",
    "Check my email.", "Is the shop open on Sunday?", "Let's play a game.",
    "I am learning English.", "The baby is crying.", "Do you like music?", "Goodbye, see you soon.",
    "Add milk to the shopping list.", "What is the exchange rate of the euro?",
    "My internet connection is down.", "I want to learn how to swim.", "Lower the volume please.",
    "Is it going to rain tomorrow?", "Who invented the telephone?", "Okay.", "Yes, of course.",
    "No, thank you.", "I don't understand.", "Can you repeat that?", "Hello there!",
]

# --------------------------------------------------------------------------- bruit
WORDS = ["blue", "table", "running", "quickly", "banana", "seven", "under", "music", "cloud",
         "green", "window", "eat", "the", "of", "and", "phone", "happy", "river", "chair", "sleep"]
KEYBOARD_ROWS = ["qwertyuiop", "asdfghjkl", "zxcvbnm", "azertyuiop", "qsdfghjklm"]


def noise_sentence(rng: random.Random, kind: str, cities: list[str]) -> str:
    if kind == "random_chars":
        return " ".join("".join(rng.choices(string.ascii_lowercase, k=rng.randint(2, 8)))
                        for _ in range(rng.randint(1, 5)))
    if kind == "keyboard_mash":
        row = rng.choice(KEYBOARD_ROWS)
        start = rng.randint(0, len(row) - 4)
        return row[start:start + rng.randint(4, len(row) - start)] + rng.choice(["", " ", "!!", "?"])
    if kind == "word_salad":
        words = rng.sample(WORDS, rng.randint(3, 7))
        if rng.random() < 0.5:  # salade de mots contenant une ville : piège supplémentaire
            words.insert(rng.randrange(len(words) + 1), rng.choice(cities))
        return " ".join(words)
    if kind == "symbols":
        return "".join(rng.choices("0123456789?!.,;:-+*/#@ ", k=rng.randint(3, 15))).strip() or "???"
    if kind == "repeated":
        return (rng.choice(["a", "ha", "lol", "ok", "mmm", "uh"]) + " ") * rng.randint(2, 6)
    raise ValueError(kind)


NOISE_KINDS = ["random_chars", "keyboard_mash", "word_salad", "symbols", "repeated"]


# --------------------------------------------------------------------------- villes
def load_cities() -> dict[str, list[str]]:
    """Nom officiel -> formes de surface possibles (nom officiel en premier, puis alias)."""
    cities = {}
    with CITIES_FILE.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            aliases = [a.strip() for a in (row.get("aliases") or "").split("|") if a.strip()]
            cities[row["name"]] = [row["name"], *aliases]
    return cities


def strip_accents(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def surface(rng: random.Random, official: str, cities: dict[str, list[str]]) -> str:
    """Forme d'une ville telle qu'un utilisateur (ou un traducteur) pourrait l'écrire."""
    forms = cities[official]
    name = official if rng.random() < 0.75 or len(forms) == 1 else rng.choice(forms[1:])
    r = rng.random()
    if r < 0.15:
        name = name.lower()
    elif r < 0.25:
        name = strip_accents(name)
    elif r < 0.30:
        name = name.replace("-", " ")
    return name


# --------------------------------------------------------------------------- augmentation
def typo(rng: random.Random, word: str) -> str:
    if len(word) < 3:
        return word
    i = rng.randrange(1, len(word) - 1)
    op = rng.choice(["swap", "drop", "double", "replace"])
    if op == "swap":
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if op == "drop":
        return word[:i] + word[i + 1:]
    if op == "double":
        return word[:i] + word[i] + word[i:]
    return word[:i] + rng.choice(string.ascii_lowercase) + word[i + 1:]


def augment(rng: random.Random, text: str, protected: set[str]) -> tuple[str, list[str]]:
    """Fautes de frappe, minuscules, ponctuation retirée. Les villes (protected) gardent leur forme,
    pour que les colonnes departure/destination restent exactes."""
    applied = []
    if rng.random() < 0.30:
        # Les villes sont masquées le temps d'introduire les fautes, puis restaurées.
        masks = {}
        for k, city in enumerate(sorted(protected, key=len, reverse=True)):
            if city and city in text:
                masks[f"\x00{k}\x00"] = city
                text = text.replace(city, f"\x00{k}\x00")
        tokens = text.split(" ")
        candidates = [i for i, t in enumerate(tokens) if "\x00" not in t
                      and len(t.strip(string.punctuation)) >= 3]
        cues = [i for i in candidates if tokens[i].strip(string.punctuation).lower() in CUE_WORDS]
        n = min(len(candidates), rng.randint(1, 2))
        # Les mots-indices sont visés en priorité (deux fois sur trois), sinon un mot au hasard.
        chosen = rng.sample(cues, min(len(cues), n)) if cues and rng.random() < 0.67 else []
        others = [i for i in candidates if i not in chosen]
        chosen += rng.sample(others, min(len(others), n - len(chosen)))
        for i in chosen:
            tokens[i] = typo(rng, tokens[i])
        text = " ".join(tokens)
        for mask, city in masks.items():
            text = text.replace(mask, city)
        applied.append("typo")
    if rng.random() < 0.25:
        text = text.lower()
        applied.append("lowercase")
    if rng.random() < 0.15:
        text = re.sub(r"[?.!,]+", "", text).strip()
        applied.append("no_punct")
    return text, applied


def clean(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([?.!,])", r"\1", text)


# --------------------------------------------------------------------------- génération
def fill_trip(rng, template, cities):
    names = list(cities)
    dep, dst, via = rng.sample(names, 3)
    dep_s, dst_s, via_s = (surface(rng, c, cities) for c in (dep, dst, via))
    text = template.format(dep=dep_s, dst=dst_s, via=via_s, time=rng.choice(TIMES),
                           mode=rng.choice(MODES), person=rng.choice(PEOPLE), n=rng.choice(COUNTS))
    has = lambda key: "{" + key + "}" in template
    return clean(text), {
        "departure": dep_s if has("dep") else "",
        "destination": dst_s if has("dst") else "",
        "via": via_s if has("via") else "",
    }, {dep_s, dst_s, via_s}


def fill_hard_neg(rng, template, cities):
    c1, c2 = rng.sample(list(cities), 2)
    c1_s, c2_s = surface(rng, c1, cities), surface(rng, c2, cities)
    text = template.format(c1=c1_s, c2=c2_s, person=rng.choice(PEOPLE), mode=rng.choice(MODES),
                           time=rng.choice(TIMES), day=rng.choice(DAYS), name=rng.choice(NAMES))
    return clean(text), {"departure": "", "destination": "", "via": ""}, {c1_s, c2_s}


def build(size: int, seed: int, out_dir: Path = OUT_DIR) -> list[dict]:
    rng = random.Random(seed)
    cities = load_cities()
    city_forms = [f for forms in cities.values() for f in forms]
    rows = []

    def add(text, label, category, subcategory, template_id, places, augmented, split=None):
        rows.append({"text": text, "label": label, "category": category, "subcategory": subcategory,
                     "template_id": template_id, **places, "augmented": augmented, "split": split})

    def from_templates(templates, prefix, category, label, filler, n_total, augment_rate):
        per_template = max(1, round(n_total / len(templates)))
        for i, (sub, tpl) in enumerate(templates):
            tid = f"{prefix}{i:03d}"
            seen = set()
            for _ in range(per_template * 4):  # marge pour absorber les doublons
                if len(seen) >= per_template:
                    break
                text, places, protected = filler(rng, tpl, cities)
                aug = []
                if rng.random() < augment_rate:
                    text, aug = augment(rng, text, protected)
                    if "lowercase" in aug:  # les colonnes de villes suivent la forme écrite
                        places = {k: v.lower() for k, v in places.items()}
                if text.lower() in seen:
                    continue
                seen.add(text.lower())
                add(text, label, category, sub, tid, places, "|".join(aug))

    n = {k: round(v * size) for k, v in MIX.items()}
    from_templates(TRIP_TEMPLATES, "T", "trip", 1, fill_trip, n["trip"], 0.45)
    from_templates(HARD_NEG_TEMPLATES, "H", "hard_negative", 0, fill_hard_neg,
                   n["hard_negative"] - 3 * len(AMBIGUOUS_WORD_SENTENCES), 0.65)  # plus d'augmentation :
    # les négatifs doivent recevoir au moins autant de fautes que les positifs

    empty = {"departure": "", "destination": "", "via": ""}
    for i, (sub, text) in enumerate(AMBIGUOUS_WORD_SENTENCES):
        # dict.fromkeys : dédoublonne en gardant l'ordre (un set rendrait le dataset non reproductible)
        variants = dict.fromkeys([text, text.lower(), augment(rng, text, set())[0]])
        for v in variants:
            add(clean(v), 0, "hard_negative", sub, f"W{i:03d}", empty, "")

    per_sentence = max(1, round(n["off_topic"] / len(OFF_TOPIC)))
    for i, text in enumerate(OFF_TOPIC):
        variants = dict.fromkeys([text])
        for _ in range(per_sentence * 3):
            if len(variants) >= per_sentence:
                break
            variants[clean(augment(rng, text, set())[0])] = None
        for v in variants:
            add(v, 0, "off_topic", "off_topic", f"O{i:03d}", empty, "")

    seen = set()
    for _ in range(n["noise"] * 3):
        if len(seen) >= n["noise"]:
            break
        kind = rng.choice(NOISE_KINDS)
        text = clean(noise_sentence(rng, kind, city_forms))
        if text and text.lower() not in seen:
            seen.add(text.lower())
            add(text, 0, "noise", kind, f"N-{kind}", empty, "")

    manual = out_dir / "manual.csv"
    if manual.is_file():
        with manual.open(encoding="utf-8") as f:
            for j, r in enumerate(csv.DictReader(f)):
                add(clean(r["text"]), int(r["label"]), r.get("category") or "manual", "manual",
                    f"M{j:04d}", {"departure": r.get("departure", ""), "destination": r.get("destination", ""),
                                  "via": r.get("via", "")}, "")
    return rows


def split(rows: list[dict], seed: int) -> None:
    """Test = gabarits jamais vus à l'entraînement, tirés DANS CHAQUE TYPE DE PHRASE (sous-catégorie).

    Chaque type garde au moins MIN_TRAIN_TEMPLATES gabarits à l'entraînement : le test mesure une
    nouvelle façon d'exprimer un phénomène connu (une autre négation), jamais un phénomène absent du
    train. Un type trop petit pour en réserver un sans passer sous ce minimum reste hors du test.
    Validation = tirage dans le reste."""
    rng = random.Random(seed + 1)
    by_sub = defaultdict(set)
    for r in rows:
        if not r["template_id"].startswith(("N-", "M")):
            by_sub[(r["category"], r["subcategory"])].add(r["template_id"])
    test_templates = set()
    for key in sorted(by_sub):
        tids = sorted(by_sub[key])
        rng.shuffle(tids)
        n_test = min(max(1, round(len(tids) * TEST_TEMPLATE_SHARE)), len(tids) - MIN_TRAIN_TEMPLATES)
        test_templates.update(tids[:max(0, n_test)])
    for r in rows:
        if r["template_id"] in test_templates:
            r["split"] = "test"
        elif r["template_id"].startswith(("N-", "M")):  # bruit et phrases manuelles : tirage simple
            x = rng.random()
            r["split"] = "test" if x < 0.15 else "val" if x < 0.15 + VAL_SHARE else "train"
        else:
            r["split"] = "val" if rng.random() < VAL_SHARE else "train"

    # Une même phrase (à la casse près) ne doit jamais apparaître dans deux splits.
    owner = {}
    order = {"test": 0, "val": 1, "train": 2}
    for r in sorted(rows, key=lambda r: order[r["split"]]):
        key = r["text"].lower()
        owner.setdefault(key, r["split"])
        r["split"] = owner[key]


def dedupe(rows: list[dict]) -> list[dict]:
    seen, out = set(), []
    for r in rows:
        key = (r["text"].lower(), r["label"])
        if key not in seen:
            seen.add(key)
            out.append(r)
    return out


FIELDS = ["id", "text", "label", "category", "subcategory", "template_id",
          "departure", "destination", "via", "augmented"]


def write(rows: list[dict], seed: int, out_dir: Path = OUT_DIR) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed + 2)
    for name in ("train", "val", "test"):
        part = [r for r in rows if r["split"] == name]
        rng.shuffle(part)
        with (out_dir / f"{name}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            for i, r in enumerate(part, 1):
                w.writerow({**r, "id": f"{name}-{i:05d}"})


def report(rows: list[dict]) -> str:
    lines = ["split   total  trip  not_trip  | trip / hard_negative / off_topic / noise"]
    for name in ("train", "val", "test"):
        part = [r for r in rows if r["split"] == name]
        cats = Counter(r["category"] for r in part)
        pos = sum(r["label"] for r in part)
        lines.append(f"{name:<6} {len(part):>6} {pos:>5} {len(part) - pos:>9}  | "
                     f"{cats['trip']} / {cats['hard_negative']} / {cats['off_topic']} / {cats['noise']}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", type=int, default=4000, help="taille visée du dataset (avant dédoublonnage)")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=OUT_DIR, help="dossier de sortie (défaut : data/intent)")
    args = parser.parse_args()

    out_dir = args.out.resolve()
    rows = dedupe(build(args.size, args.seed, out_dir))
    split(rows, args.seed)
    write(rows, args.seed, out_dir)
    print(report(rows))
    print(f"\nFichiers écrits dans {out_dir} : train.csv, val.csv, test.csv")


if __name__ == "__main__":
    main()
