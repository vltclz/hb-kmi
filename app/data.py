from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CSV_PATH = BASE_DIR / "data" / "questionnaire.csv"

EXCLUDED_HOSTS = {"valentin", "gautier"}


@dataclass(frozen=True)
class HitsterSong:
    id: str
    player: str
    artist: str
    title: str
    date_label: str
    date_key: tuple[int, int, int]
    true_index: int


# 33 players in true chronological order (Valentin #9 and Gautier #16 excluded).
# Juliette & Louis (Pot) share Dalida - Mourir sur scene (Avr. 1983) -> identical date_key.
HITSTER_SONGS: list[HitsterSong] = [
    HitsterSong("dacosta", "Dacosta", "Bob Dylan", "Blowin' in the Wind", "Mai 1963", (1963, 5, 1), 0),
    HitsterSong("paul", "Paul", "Shirley Bassey", "Goldfinger", "Sept. 1964", (1964, 9, 1), 1),
    HitsterSong("virginie", "Virginie", "Tom Jones", "It's Not Unusual", "Jan. 1965", (1965, 1, 1), 2),
    HitsterSong("natasha", "Natasha", "The Turtles", "Happy Together", "Jan.–fév. 1967", (1967, 1, 15), 3),
    HitsterSong("alienor", "Aliénor", "Queen", "Bohemian Rhapsody", "Oct. 1975", (1975, 10, 1), 4),
    HitsterSong("antonin", "Antonin", "Bob Marley", "Jamming", "Juin 1977", (1977, 6, 1), 5),
    HitsterSong("eric", "Eric", "Bee Gees", "Stayin' Alive", "Nov. 1977", (1977, 11, 1), 6),
    HitsterSong("loulou", "Loulou", "Patti Smith", "Because the Night", "Mars 1978", (1978, 3, 1), 7),
    HitsterSong("pierre_louis", "Pierre-Louis", "Pierre Bachelet", "Les Corons", "Mai 1982", (1982, 5, 1), 8),
    HitsterSong("juliette", "Juliette", "Dalida", "Mourir sur scène", "Avr. 1983", (1983, 4, 1), 9),
    HitsterSong("louis", "Louis (Pot)", "Dalida", "Mourir sur scène", "Avr. 1983", (1983, 4, 1), 10),
    HitsterSong("vic", "Vic", "Dire Straits", "Walk of Life", "Mai 1985", (1985, 5, 1), 11),
    HitsterSong("papou", "Papou", "The Communards", "You Are My World", "Sept. 1985", (1985, 9, 1), 12),
    HitsterSong("mandou", "Mandou", "Gold", "Capitaine abandonné", "Nov.–déc. 1985", (1985, 11, 15), 13),
    HitsterSong("allard", "Allard", "Rage Against the Machine", "Killing in the Name", "Nov. 1992", (1992, 11, 1), 14),
    HitsterSong("antoine", "Antoine", "M-Beat feat. General Levy", "Incredible", "Juin 1994", (1994, 6, 1), 15),
    HitsterSong("charlotte", "Charlotte", "Oasis", "Don't Look Back in Anger", "Oct. 1995", (1995, 10, 1), 16),
    HitsterSong("lisa_m", "Lisa M.", "Cher", "Believe", "Oct. 1998", (1998, 10, 1), 17),
    HitsterSong("raphael", "Raphaël Sakavin", "The Offspring", "The Kids Aren't Alright", "Nov. 1998", (1998, 11, 1), 18),
    HitsterSong("hugo", "Hugo", "Saez", "Jeune et con", "Oct. 1999", (1999, 10, 1), 19),
    HitsterSong("judith", "Judith", "Toploader", "Dancing in the Moonlight", "Fév. 2000", (2000, 2, 1), 20),
    HitsterSong("tarik", "Tarik", "Daft Punk", "One More Time", "13 nov. 2000", (2000, 11, 13), 21),
    HitsterSong("papin", "Papin", "Jamiroquai", "Little L", "Août 2001", (2001, 8, 1), 22),
    HitsterSong("camilla", "Camilla", "Baby Bash feat. Frankie J", "Suga Suga", "Août 2003", (2003, 8, 1), 23),
    HitsterSong("julie", "Julie", "Gadjo feat. Alexandra Prince", "So Many Times", "2005", (2005, 1, 1), 24),
    HitsterSong("lisa_b", "Lisa B.", "Shakira feat. Wyclef Jean", "Hips Don't Lie", "Fév. 2006", (2006, 2, 1), 25),
    HitsterSong("hug", "Hug", "Nelly Furtado feat. Timbaland", "Promiscuous", "Avr. 2006", (2006, 4, 1), 26),
    HitsterSong("nini", "Nini", "Beyoncé", "Dance for You", "Juin 2011", (2011, 6, 1), 27),
    HitsterSong("victor", "Victor", "Los Pagalhós", "La Sobirana", "2012", (2012, 1, 1), 28),
    HitsterSong("mamoune", "Mamoune", "The Avener", "Fade Out Lines", "Oct. 2014", (2014, 10, 1), 29),
    HitsterSong("jo", "Jo", "JuL", "Par là", "2016", (2016, 1, 1), 30),
    HitsterSong("lucas", "Lucas", "Wallace Cleaver", "Plus rien n'est grave", "5 juin 2024", (2024, 6, 5), 31),
    HitsterSong("camille", "Camille", "JuL", "Le monde est à moi", "15 mai 2026", (2026, 5, 15), 32),
]

SONGS_BY_ID: dict[str, HitsterSong] = {s.id: s for s in HITSTER_SONGS}

LOUP_GAROU_NAMES: list[str] = [
    "Les Loup-Garous",
    "Les Petites Filles",
    "Les Sorcières",
    "Les Voyantes",
    "Les Cupidons",
    "Les Chasseurs",
    "Les Voleurs",
    "Les Renards",
    "Les Capitaines",
    "Les Anges",
    "Les Idiots du Village",
]

CHAISE_OBJECTS: list[dict[str, object]] = [
    {"round": 1, "label": "Une branche d'une certaine taille (20–50cm ou 50–100cm)"},
    {"round": 2, "label": "Un objet qu'il serait possible ET agréable de s'introduire dans l'anus"},
    {"round": 3, "label": "Un savon"},
    {"round": 4, "label": "Une ceinture"},
    {"round": 5, "label": "Une tartine qu'on se mangerait bien au petit dej"},
    {"round": 6, "label": "Un Doliprane"},
    {"round": 7, "label": "Une boule de billard"},
    {"round": 8, "label": "Une chaussure en 44"},
    {"round": 9, "label": "Une clope roulée"},
    {"round": 10, "label": "Camille (final boss !)"},
]

POINTS_COMMUNS_SPEC: list[dict[str, object]] = [
    {
        "id": 1,
        "short": "Plongée",
        "label": "J'ai déjà fait de la plongée dans ma vie",
        "csv_column": "Avez vous déjà fait de la plongée sous marine dans votre vie?",
    },
    {
        "id": 2,
        "short": "Sud d'Angoulême",
        "label": "Je vis plus au sud que Angoulême",
        "csv_column": "Vivez vous plus au sud que la ville d'Angoulême?",
    },
    {
        "id": 3,
        "short": "Études / travail",
        "label": "J'ai déjà étudié ou travaillé avec Camille",
        "csv_column": "Avez vous étudié ou travaillé avec Camille?",
    },
    {
        "id": 4,
        "short": "Né·e après 1995",
        "label": "Je suis né·e après 1995 (1996 et plus tard)",
        "csv_column": "Êtes vous né(e) après 1995 (c'est à dire 1996 et plus tard)?",
    },
    {
        "id": 5,
        "short": "Brésil",
        "label": "Je suis déjà allé·e au Brésil",
        "csv_column": "Êtes vous déjà allé au Brésil?",
    },
    {
        "id": 6,
        "short": "Tatoué·e",
        "label": "Je suis tatoué·e",
        "csv_column": "Avez vous un ou plusieurs tatouages?",
    },
    {
        "id": 7,
        "short": "Étranger avec Camille",
        "label": "J'ai déjà été à l'étranger avec Camille",
        "csv_column": "Avez vous déjà été à l'étranger avec Camille?",
    },
    {
        "id": 8,
        "short": "Plus grand·e que Camille",
        "label": "Je suis plus grand·e (ou même taille) que Camille (1m69)",
        "csv_column": "Êtes vous plus grand - ou de la même taille - que Camille (1m69)?",
    },
    {
        "id": 9,
        "short": "Yeux marrons",
        "label": "J'ai les yeux marrons (marron-vert et noisette ça compte)",
        "csv_column": "Avez vous les yeux marrons comme Camille? (marron-vert ou noisette c'est marron arrêtez de faire les intéressants)",
    },
    {
        "id": 10,
        "short": "Tiré les cartes",
        "label": "Camille m'a déjà tiré les cartes",
        "csv_column": "Camille vous a-t-elle déjà tiré les cartes (afin de prédire votre avenir)?",
    },
]


def load_points_communs_questions(csv_path: Path = CSV_PATH) -> list[dict[str, object]]:
    """Parse questionnaire CSV, deduplicating by respondent (Valentin & Gautier included -> 34)."""
    seen: dict[str, dict[str, str]] = {}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            raw_name = (row.get("Qui êtes vous?") or "").strip()
            if not raw_name:
                continue
            norm = raw_name.lower()
            # Keep first occurrence (Paul submitted twice with identical answers)
            if norm not in seen:
                seen[norm] = row

    questions: list[dict[str, object]] = []
    for spec in POINTS_COMMUNS_SPEC:
        col = str(spec["csv_column"])
        yes_players: list[str] = []
        no_players: list[str] = []
        for row in seen.values():
            name = (row.get("Qui êtes vous?") or "").strip()
            ans = (row.get(col) or "").strip().lower()
            if ans == "oui":
                yes_players.append(name)
            else:
                no_players.append(name)
        yes_players.sort(key=str.lower)
        no_players.sort(key=str.lower)
        questions.append(
            {
                "id": spec["id"],
                "short": spec["short"],
                "label": spec["label"],
                "yes_players": yes_players,
                "no_players": no_players,
                "base_count": len(yes_players),
                "total_respondents": len(seen),
            }
        )
    return questions


POINTS_COMMUNS_QUESTIONS: list[dict[str, object]] = load_points_communs_questions()
