"""Editorial preferences for FLUX WIRE.

The model rates personal interest and global significance independently. These
conservative rules also work during a Gemini outage; popularity is supporting
evidence, not a way for routine or sensational news to pass the quality gate.
"""
import re

# These gates apply to the editorial rating, before popularity or source bonuses.
MIN_TOPIC = {"world": 7, "science": 8, "tech": 7, "ai": 7,
             "games": 7, "movies": 7, "sport": 7}
PREFERENCE = {"world": 0.3, "science": 0.1, "tech": 0.6, "ai": 0.5,
              "games": 1.0, "movies": 1.0, "sport": 0.4}

# RSS sections and publications owned by the same newsroom must not count twice.
FAMILIES = {
    "motorsport": "motorsport-network", "autosport": "motorsport-network",
    "gamespot": "gamespot", "gamespot reviews": "gamespot",
    "bbc news": "bbc", "bbc business": "bbc", "bbc sport": "bbc",
    "bbc sport boxing": "bbc", "bbc sport tennis": "bbc", "bbc formula 1": "bbc",
    "the verge": "the verge", "the verge ai": "the verge",
    "mit technology review": "mit technology review",
    "mit technology review ai": "mit technology review",
    "the guardian": "guardian", "the guardian football": "guardian",
    "the guardian boxing": "guardian", "the guardian tennis": "guardian",
    "the guardian film": "guardian",
    "sky sports football": "sky sports", "sky sports tennis": "sky sports",
}


def source_count(story):
    names = {m.get("source", "").casefold().strip() for m in story.get("members", [])}
    return len({FAMILIES.get(n, n) for n in names if n})


def has(pattern, text):
    return bool(re.search(pattern, text, re.I))


FRANCHISE = (r"\b(?:harry potter|hogwarts|wizarding world|gta\s*(?:vi|6|v)?|grand theft auto|rockstar|"
             r"playstation|xbox|nintendo|switch 2|call of duty|counter-strike|minecraft|fortnite|"
             r"battlefield|elder scrolls|fallout|witcher|cyberpunk|resident evil|marvel|avengers|"
             r"spider.man|batman|superman|star wars|lord of the rings|hbo|game of thrones|"
             r"house of the dragon|avatar|jurassic|dune|disney|pixar)\b")
MAJOR_COMPANY = (r"\b(?:apple|google|alphabet|microsoft|sony|nintendo|take.two|rockstar|"
                 r"netflix|disney|warner bros|openai|nvidia|tesla|amazon|samsung|meta|intel|amd)\b")
BUSINESS_EVENT = (r"\b(?:bankrupt\w*|insolven\w*|acquir\w*|merger|acquisition|"
                  r"antitrust|mass layoffs|record fine|lawsuit|stock (?:plung\w*|surges?|crash\w*)|"
                  r"shares (?:plung\w*|surges?|crash\w*)|price hike|price increase|"
                  r"price cut|shuts? down|shutdown|data breach|major outage)\b")
GLOBAL_CRITICAL = (r"\b(?:declares? war|invasion|deadly strikes|major military attack|"
                   r"ceasefire (?:agreement|agreed|deal|begins|takes effect|collapses)|peace treaty|"
                   r"nuclear attack|nuclear war|major earthquake|tsunami|deadly earthquake|"
                   r"pandemic declared|state of emergency|assassinat\w*|coup d.etat|"
                   r"government collapses|president resigns|prime minister resigns|"
                   r"major power outage|financial crisis|market crash|banking crisis|"
                   r"presidential election results|wins? (?:the )?presidential election|"
                   r"mass shooting|terrorist attack)\b")
LOW_VALUE = (r"\b(?:what to watch|what to follow|storylines to follow|looking ahead|"
             r"everything you need to know|things you need to know|our picks|"
             r"best (?:deals|gifts|accessories|laptops|headphones)|"
             r"how to watch|where to watch|buying guide|gift guide|top \d+|"
             r"ranked from|ranked worst|\d+ most[- ](?:watched|viewed|popular)|daily horoscope|daily briefing|"
             r"rumou?rs? roundup|fans think|fans react|leak suggests|minor update|weekly patch|opinion:)\b")
ASTRONOMY = (r"\b(?:galax(?:y|ies|actic)|exoplanet\w*|distant star\w*|"
             r"supernova\w*|nebula\w*|black hole\w*|quasar\w*|stellar|"
             r"star cluster\w*|telescope image\w*|cosmic signal\w*|gravitational waves?)\b")
ASTRONOMY_EXCEPTION = (r"\b(?:first (?:ever )?(?:direct evidence|confirmed detection|"
                       r"image of a black hole|(?:confirmed )?detection of gravitational waves)|"
                       r"confirmed (?:evidence of life|extraterrestrial life|biosignature)|"
                       r"asteroid (?:impact threat|on collision course)|"
                       r"planetary defense|overturns? (?:a |the )?(?:theory|model)|"
                       r"rewrites? (?:the laws of physics|our understanding of the universe))\b")
RESEARCH_ROUTINE = (r"\b(?:in mice|in rats|mouse model|lab-grown cells|"
                    r"may (?:someday|one day)|could (?:someday|one day)|"
                    r"observational study|correlation|small pilot study|"
                    r"new species (?:of |discovered)|potential link|preliminary results)\b")
MEDICAL_BREAKTHROUGH = (r"\b(?:first (?:ever )?(?:approved|successful human|human gene therapy)|"
                        r"(?:fda|ema|regulator|regulators) (?:approves?|clears?)|"
                        r"approved (?:a |the )?(?:new )?(?:vaccine|drug|treatment|gene therapy)|"
                        r"gene therapy (?:cures?|reverses?|restores?)|"
                        r"clinical trial.{0,80}(?:cuts? mortality|reduces? deaths|"
                        r"significantly improves|successful|effective|remission)|"
                        r"first (?:commercial )?fusion power|net energy gain|"
                        r"first (?:ever )?(?:human transplant|organ transplant)|"
                        r"major breakthrough in (?:energy|physics|medicine|cancer))\b")
SPACE_EVENT = (r"\b(?:moon landing|lands? on (?:the moon|mars)|"
               r"crewed (?:lunar|mars|space) mission|(?:spacex|nasa|esa) launches?|"
               r"starship (?:launch|landing|explosion)|space station emergency|"
               r"asteroid (?:sample return|impact threat)|first (?:ever )?spacecraft)\b")
F1 = r"\b(?:formula[ -]?1|f1|grand prix|verstappen|hamilton|ferrari|red bull|mclaren|fia)\b"
F1_EVENT = (r"\b(?:wins? (?:the )?(?:grand prix|race|sprint|championship|"
            r"world title)|race winner|(?:pole position|takes? pole)|qualifying results|"
            r"race results|(?:f1 |formula 1 )?calendar (?:confirmed|announced)|grand prix (?:cancelled|canceled)|(?:fia|stewards) (?:confirm|announce|change|penaliz\w*|"
            r"disqualif\w*|ban\w*)|technical regulations?|driver (?:signing|transfer)|"
            r"signs? (?:a |new |for |with )?(?:contract|ferrari|mercedes|mclaren|red bull)|"
            r"replaces?|joins? (?:ferrari|mercedes|mclaren|red bull)|"
            r"team principal (?:appointed|leaves|sacked))\b")
SPORT_MAJOR = (r"\b(?:champions league|world cup|euro 20\d\d|ballon d.or|"
               r"grand slam|wimbledon|australian open|us open|roland garros|"
               r"world heavyweight champion|title fight|world championship|"
               r"wins? the final|wins? the title|record.breaking|"
               r"signs? for (?:real madrid|barcelona|manchester united|liverpool)|"
               r"transfer confirmed|retires? from|disqualif\w*)\b")
FOOTBALL_CLUBS = (r"\b(?:real madrid|barcelona|manchester city|manchester united|"
                  r"liverpool|arsenal|chelsea|bayern munich|paris saint.germain|psg|"
                  r"inter milan|ac milan|juventus|atletico madrid)\b")
FOOTBALL_EVENT = (r"\b(?:wins?|beats?|defeats?|draws?|eliminat\w*|"
                  r"signs?|confirmed transfer|appoints?|sacks?|title race|"
                  r"champions league|premier league title)\b")
GAME_MOVIE_EVENT = (r"\b(?:release date|launch date|premieres?|opens? in cinemas|"
                    r"now available|out now|releases?|released|launches|delayed|postponed|cancel\w*|"
                    r"announc\w*|unveil\w*|reveals?|first trailer|official trailer|first look|first footage|"
                    r"confirmed casting|cast as|box office record|box office opening|"
                    r"oscar\w*|emmy\w*|golden globe\w*|metacritic|rotten tomatoes|"
                    r"critic\w* (?:score|reviews?|rating|reception)|"
                    r"review roundup|review embargo|review scores?|reviews? are in|"
                    r"free to keep|free giveaway|free on epic|major expansion|"
                    r"studio (?:closes?|shuts down)|mass layoffs|lawsuit|scandal|"
                    r"data breach|antitrust|record fine|controversy)\b")
TECH_EVENT = (r"\b(?:launches?|unveils?|announces?|released|flagship|"
              r"first commercial|new model|benchmark record|major breakthrough|"
              r"recalls?|major outage|data breach|security vulnerability|"
              r"zero.day|critical vulnerability|banned|fined|price cut)\b")


def _texts(story):
    members = story.get("members", [])
    titles = " | ".join(str(m.get("title", "")) for m in members)
    text = " | ".join(f"{m.get('title', '')} {str(m.get('summary', ''))[:350]}"
                      for m in members)
    return titles, text


def astronomy_is_routine(story):
    if story.get("category") != "science":
        return False
    title, text = _texts(story)
    return has(ASTRONOMY, title) and not has(ASTRONOMY_EXCEPTION, text)


def fallback_rating(story):
    """Return a cautious interest/world rating and reason without any API call."""
    category = story.get("category", "")
    titles, text = _texts(story)
    count = source_count(story)
    global_event = has(GLOBAL_CRITICAL, titles) and not has(r"\b(?:what if|could|might|would|scenario|opinion|simulation|fictional)\b", titles)
    # Require corroboration for the highest global override during a model outage.
    if global_event and (count >= 2 or category == "world"):
        trusted_world = category == "world" and any(
            m.get("source", "").casefold() in ("bbc news", "the guardian", "al jazeera", "france 24")
            for m in story.get("members", [])
        )
        return 9, 9 if count >= 2 or trusted_world else 8, "значимое мировое событие"
    if has(LOW_VALUE, titles):
        return 3, 2, "подборка или обзор без нового события"
    if category == "science":
        if has(ASTRONOMY, titles):
            if has(ASTRONOMY_EXCEPTION, text):
                return 9, 7, "исключительное космическое открытие"
            return 4, 3, "рядовая астрономия"
        if has(RESEARCH_ROUTINE, titles) and not has(MEDICAL_BREAKTHROUGH, titles):
            return 4, 3, "предварительное исследование"
        if has(MEDICAL_BREAKTHROUGH, text) or has(SPACE_EVENT, titles):
            return 9, 7, "научный или космический прорыв"
        # Ordinary publications are not promoted simply because several sites reprint them.
        return (8, 6, "широко освещённое практическое открытие") if (
            count >= 3 and has(r"\b(?:proven|validated|breakthrough|clinical trial|patent|prototype)\b", titles)
            and has(r"\b(?:cancer|disease|energy|battery|water|treatment|health|robot\w*)\b", text)
        ) else (5, 4, "научный результат без ясного практического эффекта")
    if category in ("games", "movies"):
        franchise, event = has(FRANCHISE, text), has(GAME_MOVIE_EVENT, titles)
        if has(r"\b(?:calls? for|hopes? (?:to|for)|wants? (?:to|a)|would like|could return|"
               r"might return|teases? possible)\b", titles) and not has(
               r"\b(?:official release date|is confirmed|has been confirmed|official trailer)\b", titles):
            return 5, 3, "пожелание или предположение вместо нового события"
        is_review = any(item_milestone(member) == "review" for member in story.get("members", []))
        if is_review:
            if franchise:
                return (9 if has(r"\b(?:metacritic|rotten tomatoes|review roundup|review scores?|reviews? are in)\b", titles) else 8), 5, "рецензия на крупную франшизу"
            if has(r"\b(?:metacritic|rotten tomatoes|review roundup|review scores?)\b", titles):
                return 8, 5, "значимые оценки критиков"
            return 7 if count >= 2 else 6, 4, "рецензия на новый релиз"
        if franchise and event:
            return 9, 6, "важное событие знакомой франшизы"
        if event:
            return 8 if count >= 2 or has(r"\b(?:oscar\w*|box office record|metacritic|rotten tomatoes|reviews? are in|free to keep)\b", titles) else 7, 5, "релиз, оценки или событие индустрии"
        if has(r"\b(?:review|reviews)\b", titles):
            return (8, 5, "рецензия на крупную франшизу") if franchise else (6, 4, "рядовая рецензия")
        if has(MAJOR_COMPANY, titles) and has(BUSINESS_EVENT, titles):
            return 8, 6, "важное изменение компании индустрии"
    if category == "sport":
        if has(F1, text) or any(m.get("source", "").casefold() in
                               ("motorsport", "autosport", "bbc formula 1") for m in story.get("members", [])):
            return (9, 6, "важное событие Формулы-1") if has(F1_EVENT, titles) else (5, 3, "рядовая новость Формулы-1")
        if has(SPORT_MAJOR, titles):
            return 8, 6, "значимое спортивное событие"
        if has(FOOTBALL_CLUBS, titles) and has(FOOTBALL_EVENT, titles):
            return 8, 6, "событие значимого футбольного клуба"
        if has(r"\b(?:match|fixture|preview|press conference|score prediction|interview|"
               r"appoint\w*|head coach|transfer rumour|manager rumours)\b", titles):
            return 5, 4, "рядовое спортивное событие"
    if category in ("tech", "ai", "world"):
        if has(MAJOR_COMPANY, titles) and has(BUSINESS_EVENT, titles):
            return 9, 7, "существенное событие интересной компании"
        if category != "world" and has(TECH_EVENT, titles):
            return (8, 6, "значимая технологическая новость") if (
                has(MAJOR_COMPANY, text) or count >= 2
            ) else (7, 5, "технологический анонс")
        if has(BUSINESS_EVENT, titles) and not global_event:
            return (7, 6, "широко освещённое экономическое событие") if count >= 3 else (5, 4, "рядовая экономическая новость")
    # Keep a way for important unexpected stories to enter when the model is down.
    if count >= 3:
        return 7, 6, "широко обсуждаемое событие"
    return 5, 4, "без явного признака значимости"


# Separate factual milestones of the same franchise; a release, critical
# reception and delay are distinct events, not interchangeable paraphrases.
MILESTONES = (
    ("review", r"\b(?:metacritic|rotten tomatoes|review\w*|critic\w*|critical reception|"
               r"рецензи\w*|оценк\w* критик\w*|отзыв\w* критик\w*)\b"),
    ("delay", r"\b(?:delay\w*|postpon\w*|перенос\w*|отлож\w*)\b"),
    ("trailer", r"\b(?:trailer|teaser|трейлер\w*|тизер\w*)\b"),
    ("release", r"\b(?:launches|released|now available|out now|premieres?|"
                r"релиз\w*|премьер\w*|выш\w+|выход\w*)\b"),
    ("announcement", r"\b(?:announc\w*|unveil\w*|release date|launch date|"
                     r"анонс\w*|дат\w* выхода)\b"),
)


def milestone(title):
    for kind, pattern in MILESTONES:
        # "release date" is an announcement; the release must actually happen.
        if kind == "release" and has(r"\b(?:release date|launch date|premiere date|дат\w* выхода)\b", title):
            continue
        if has(pattern, title):
            return kind
    return None


def distinct_milestone(category, first, second):
    if category not in ("games", "movies"):
        return False
    a, b = milestone(first), milestone(second)
    return bool(a and b and a != b)


def item_milestone(item):
    """Use a dedicated review feed/URL when the headline is not labelled review."""
    if isinstance(item, str):
        return milestone(item)
    if item.get("milestone"):
        return item["milestone"]
    if item.get("source", "").casefold().endswith(" reviews") or has(r"/reviews?/", item.get("link", "")):
        return "review"
    return milestone(item.get("title", ""))


def distinct_events(category, first, second):
    if category not in ("games", "movies"):
        return False
    a, b = item_milestone(first), item_milestone(second)
    return bool(a and b and a != b)
