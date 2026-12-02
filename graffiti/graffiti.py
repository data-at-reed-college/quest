import csv
import re
import unicodedata
from collections import Counter
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer  
from wordcloud import STOPWORDS, WordCloud  
import nltk
from nltk.corpus import wordnet
from nltk.stem import WordNetLemmatizer
from transformers import pipeline


#### Read in ------------------------------------
# each row becomes a dictionary: {column name: value}
with open("graffiti/graffiti_response.csv", newline="", encoding="utf-8-sig") as file:
    responses = list(csv.DictReader(file))

#### Clean text ------------------------------------

# curly quotes -> straight quotes, so "it’s" and "it's" count as the same word
STRAIGHT_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})

# Standardize characters and spacing without changing any words
def clean_text(text):
    text = unicodedata.normalize("NFKC", text)  # fix lookalike characters
    text = text.translate(STRAIGHT_QUOTES)
    return " ".join(text.split())  # remove line breaks and extra spaces

# keep the original text and add the cleaned version next to it
for row_id, row in enumerate(responses, start=1):
    row["id"] = row_id
    row["clean"] = clean_text(row["response"])

# drop blank responses (after numbering, so ids still match the sheet's order)
responses = [row for row in responses if row["clean"]]

#### Check ------------------------------------
changed_counts = [
    row["id"] for row in responses
    if len(row["response"].split()) != len(row["clean"].split())
]

# should equal 0 if cleaning worked without deleting stuff
print(f"ids where the word count changed: {changed_counts}")

#### Sentiment by Individual ------------------------------------
# VADER scores text using a word list plus rules for negation ("not good"),
# intensifiers ("very"), capitals, punctuation, and "but"
# read more: https://github.com/cjhutto/vaderSentiment
# How VADER works
#Looks up each word in its word list, where words have a score from -4 (most negative) to 4 (most positive). It has 7,506 entries: 7,209 plain words and 297 emoticons or other symbols. Emojis are in a separate list of 3,570. Words not in the list score 0.
#Adjusts the score for each word using nearby words and formatting. Boosters like "very" make a score stronger. Negations like "not" reverse it and weaken it. ALL CAPS adds emphasis when only some words are capitalized.
#Handles "but" by putting more weight on the part after it.
#Adds a boost for exclamation marks.
#Adds up the scores and squeezes the total into -1 to 1. The formula is x / sqrt(x² + 15), where x is the total.

analyzer = SentimentIntensityAnalyzer()

# use VADER's suggested cutoffs for sentiment score
def label_sentiment(score):
    if score >= 0.05:
        return "positive"
    if score <= -0.05:
        return "negative"
    return "neutral"

# compound is the overall score, from -1 (most negative) to 1 (most positive)
for row in responses:
    row["compound"] = analyzer.polarity_scores(row["clean"])["compound"]
    row["sentiment"] = label_sentiment(row["compound"])

# show individual row assessment
for row in responses:
    print(f"{row['id']:>3} {row['sentiment']}")

# show totals
for label in ["positive", "neutral", "negative"]:
    count = sum(row["sentiment"] == label for row in responses)
    print(f"{label}: {count}")

# see example
row = responses[6]   # row 7, because Python is base 0
print(repr(row["clean"]))
print(analyzer.polarity_scores(row["clean"]))

# list responses from lowest to highest score, to read them against their text
for row in sorted(responses, key=lambda row: row["compound"]):
    print(f"{row['id']:>3} {row['compound']:>6.2f}  {row['clean'][:70]}")

#### Visualize Individual VADER ------------------------------------
# one bar per response, sorted so the most positive response is at the top
ordered = sorted(responses, key=lambda row: row["compound"])

# blue = positive, gray = neutral, red = negative
colors = {"positive": "#262626", "neutral": "#646464", "negative": "#a6a6a6"}

fig, ax = plt.subplots(figsize=(8, 9))

# y positions are 0, 1, 2, ... so the bars keep the sorted order
ax.barh(
    range(len(ordered)),
    [row["compound"] for row in ordered],
    color=[colors[row["sentiment"]] for row in ordered],
    height=0.7,
)

ax.set_xlim(-1, 1)
ax.set_xlabel("VADER compound score")
ax.set_ylabel("Individual responses")
ax.set_title("Sentiment score for each response", loc="center")

# light grid lines behind the bars, and no box around the plot
ax.xaxis.grid(True, color="#e1e0d9", linewidth=1)

# legend with the count in each group
legend_items = [
    Patch(color=color, label=f"{label} ({sum(row['sentiment'] == label for row in responses)})")
    for label, color in colors.items()
]
ax.legend(handles=legend_items, loc="lower right", frameon=False)

plt.tight_layout()
plt.savefig("graffiti/graffiti_scores.png", dpi=200)  # save before show()
plt.show()

#### Word cloud based on individuals -------------------------
# words to leave out: the package's list of common words (the, and, is, ...),
# the topic words, and filler words that show up in many responses
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "makes", "allows", "people", "way"}
skip_words = STOPWORDS | topic_words | extra_words

# split responses into two groups using the VADER label for the whole response
# (neutral is only one response, so it joins the negative ones)
groups = ["Positive", "Not positive"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many responses in each group use each word (once per response)
for row in responses:
    group = "Positive" if row["sentiment"] == "positive" else "Not positive"
    group_sizes[group] += 1
    words = {w.strip("'") for w in re.findall(r"[a-z']+", row["clean"].lower())}
    group_counts[group].update(w for w in words if w and w not in skip_words)

# a word must be used in at least this many responses to appear
min_responses = {"Positive": 4, "Not positive": 2}
group_colors = {"Positive": "#525252", "Not positive": "#525252"}

# one cloud per group, positive on the left; word size shows how many responses use it
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, group in zip(axes, groups):
    common_words = {
        word: n for word, n in group_counts[group].items()
        if n >= min_responses[group]
    }
    cloud = WordCloud(
        width=700,
        height=600,
        background_color="white",
        margin=12,
        color_func=lambda *args, **kwargs: group_colors[group],
        prefer_horizontal=1.0,  # keep all words horizontal so they are easier to read
        random_state=42,  # keeps the layout the same each run
    ).generate_from_frequencies(common_words)
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

plt.tight_layout(rect=(0, 0, 1, 1))
plt.savefig("graffiti/graffiti_wordclouds_individual.png", dpi=200)  # save before show()
plt.show()

#### Sentiment by Sentence ------------------------------------
# score each sentence on its own, so a response with one good sentence and one
# bad sentence can count toward both sides

# split after . ! or ? when a space follows (the punctuation stays with its sentence)
def split_sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text) if s]

# each response gets a list of sentences, each with its own score and label
for row in responses:
    row["sentences"] = []
    for text in split_sentences(row["clean"]):
        compound = analyzer.polarity_scores(text)["compound"]
        row["sentences"].append({
            "text": text,
            "compound": compound,
            "sentiment": label_sentiment(compound),
        })

# show totals
for label in ["positive", "neutral", "negative"]:
    count = sum(s["sentiment"] == label for row in responses for s in row["sentences"])
    print(f"sentences {label}: {count}")

# see example: response 7
for s in responses[5]["sentences"]:
    print(f"{s['compound']:>6.2f} {s['sentiment']:<9} {s['text']}")

#### Word cloud no lemma ------------------------------------
# words to leave out: the package's list of common words (the, and, is, ...),
# the topic words, and filler words that show up in many responses
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "makes", "allows", "people", "way"}
skip_words = STOPWORDS | topic_words | extra_words

# split sentences into two groups using their VADER label
# (neutral sentences are left out of both clouds)
groups = ["Positive", "Negative"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many sentences in each group use each word (once per sentence)
for row in responses:
    for sentence in row["sentences"]:
        if sentence["sentiment"] == "neutral":
            continue
        group = sentence["sentiment"].capitalize()   # "positive" -> "Positive"
        group_sizes[group] += 1
        words = {w.strip("'") for w in re.findall(r"[a-z']+", sentence["text"].lower())}
        group_counts[group].update(w for w in words if w and w not in skip_words)

# a word must be used in at least this many sentences to appear
min_sentences = {"Positive": 4, "Negative": 2}
group_colors = {"Positive": "#525252", "Negative": "#525252"}

# one cloud per group, positive on the left; word size shows how many sentences use it
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, group in zip(axes, groups):
    common_words = {
        word: n for word, n in group_counts[group].items()
        if n >= min_sentences[group]
    }
    cloud = WordCloud(
        width=700,
        height=600,
        background_color="white",
        margin=12,
        color_func=lambda *args, **kwargs: group_colors[group],
        prefer_horizontal=1.0,  # keep all words horizontal so they are easier to read
        random_state=42,  # keeps the layout the same each run
    ).generate_from_frequencies(common_words)
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

plt.tight_layout(rect=(0, 0, 1, 1))
plt.savefig("graffiti/graffiti_wordclouds_sentence.png", dpi=200)  # save before show()  
plt.show()

#### Lemmatization ------------------------------------
# lemmatizing turns each word into its dictionary form ("seeing" -> "see")
lemmatizer = WordNetLemmatizer()

# the lemmatizer needs each word's part of speech ("painting" the verb and
# "painting" the noun lemmatize differently), so this translates the tagger's
# labels into the four the lemmatizer knows
def wordnet_pos(tag):
    if tag.startswith("V"):
        return wordnet.VERB
    if tag.startswith("J"):
        return wordnet.ADJ
    if tag.startswith("R"):
        return wordnet.ADV
    return wordnet.NOUN   # everything else is treated as a noun

# words the tagger sometimes calls verbs, but that mean nouns in these responses
# ("chemistry building" should stay "building", not become "build")
always_noun = {"building"}

def lemmatize_word(word, tag):
    pos = wordnet.NOUN if word in always_noun else wordnet_pos(tag)
    return lemmatizer.lemmatize(word, pos)

# tag and lemmatize every sentence (the tagger works better on one sentence at a time)
# keep each (word, lemma) pair, so stopwords can be removed using the original word
for row in responses:
    for sentence in row["sentences"]:
        words = [w.strip("'") for w in re.findall(r"[a-z']+", sentence["text"].lower())]
        words = [w for w in words if w]
        sentence["tokens"] = [
            (word, lemmatize_word(word, tag))
            for word, tag in nltk.pos_tag(words)
        ]

# see which words changed, and how often
changes = Counter(
    (word, lemma)
    for row in responses
    for sentence in row["sentences"]
    for word, lemma in sentence["tokens"]
    if word != lemma
)
print(changes.most_common(25))

#### Word cloud w/ lemma ------------------------------------
# words to leave out: the package's list of common words (the, and, is, ...),
# the topic words, and filler words that show up in many responses
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "people", "way", "see", "make", "space"}
skip_words = STOPWORDS | topic_words | extra_words

# split sentences into two groups using their VADER label
# (neutral sentences are left out of both clouds)
groups = ["Positive", "Negative"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many sentences in each group use each word (once per sentence),
# counting the lemma ("seeing" and "see" both count as "see")
for row in responses:
    for sentence in row["sentences"]:
        if sentence["sentiment"] == "neutral":
            continue
        group = sentence["sentiment"].capitalize()   # "positive" -> "Positive"
        group_sizes[group] += 1
        # drop a word if its original form or its lemma is on the skip list
        lemmas = {
            lemma for word, lemma in sentence["tokens"]
            if word not in skip_words and lemma not in skip_words
        }
        group_counts[group].update(lemmas)

# a word must be used in at least this many sentences to appear
min_sentences = {"Positive": 4, "Negative": 3}
group_colors = {"Positive": "#525252", "Negative": "#525252"}

# one cloud per group, positive on the left; word size shows how many sentences use it
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, group in zip(axes, groups):
    common_words = {
        word: n for word, n in group_counts[group].items()
        if n >= min_sentences[group]
    }
    cloud = WordCloud(
        width=700,
        height=600,
        background_color="white",
        margin=12,
        color_func=lambda *args, **kwargs: group_colors[group],
        prefer_horizontal=1.0,  # keep all words horizontal so they are easier to read
        random_state=42,  # keeps the layout the same each run
    ).generate_from_frequencies(common_words)
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

plt.tight_layout(rect=(0, 0, 1, 1))
plt.savefig("graffiti/graffiti_wordclouds_sentence_lemma.png", dpi=200)  # save before show()  
plt.show()



#### Pre-trained model (zero-shot) ------------------------------------
# a zero-shot model was trained to judge whether one sentence follows from another,
# so we can hand it our own labels and it picks the one that fits each response best
# no training on our data is needed
# the model downloads from Hugging Face the first time and is saved on this computer
classifier = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")


# score every response with one set of labels, save the results, and print one line per response
# name: a short name for this wording (results are saved under it, so runs don't overwrite each other)
# labels: three labels phrased as stances toward graffiti, not as good or bad feelings
def score_stance(name, labels):
    print(f"\n--- {name} ---")
    for row in responses:
        result = classifier(row["clean"], candidate_labels=labels)
        # labels come back sorted from most to least likely
        # gap = top score minus runner-up (a small gap means the model could not decide)
        row[name] = {
            "label": result["labels"][0],
            "score": result["scores"][0],
            "gap": result["scores"][0] - result["scores"][1],
            "scores": dict(zip(result["labels"], result["scores"])),  # every label's score
        }
        print(f"{row['id']:>3}  VADER {row['sentiment']:<8} model {row[name]['label']:<38} "
              f"{row[name]['score']:.2f}  gap {row[name]['gap']:.2f}")

# each wording to try: add a new line here to test another
score_stance("stance 1", ["thinks there should be no limit on graffiti", "thinks there should be no graffiti", "neutral about graffiti"])
score_stance("stance 2", ["thinks graffiti should not be banned", "thinks graffiti should be banned", "neutral about graffiti"])
score_stance("stance 3", ["pro graffiti", "anti graffiti", "neutral about graffiti"])

# show totals for stance 3
for label, count in Counter(row["stance 3"]["label"] for row in responses).most_common():
    print(f"stance 3 {label}: {count}")


#### Visualize Individual Stance 3 ------------------------------------
# one bar per response, sorted so the most pro-graffiti response is at the top
# bar length = score for "pro graffiti" minus score for "anti graffiti" (-1 to 1, like VADER's compound)
for row in responses:
    row["stance_diff"] = row["stance 3"]["scores"]["pro graffiti"] - row["stance 3"]["scores"]["anti graffiti"]
ordered = sorted(responses, key=lambda row: row["stance_diff"])

fig, ax = plt.subplots(figsize=(8, 9))

# y positions are 0, 1, 2, ... so the bars keep the sorted order
ax.barh(
    range(len(ordered)),
    [row["stance_diff"] for row in ordered],
    color="#525252",  # one color for every bar, so the length alone carries the score
    height=0.7,
)

ax.set_xlim(-1, 1)
ax.set_xlabel("Sentiment score (negative: anti, positive: pro)", fontsize=15)
ax.set_ylabel("Individual responses", fontsize=15)
ax.set_title("Sentiment score for each response", loc="center", fontsize=18)
ax.tick_params(labelsize=13)  # numbers along both axes

# light grid lines behind the bars, and no box around the plot
ax.xaxis.grid(True, color="#e1e0d9", linewidth=1)

plt.tight_layout()
plt.savefig("graffiti/graffiti_scores_stance3.png", dpi=200)  # save before show()
plt.show()

print("\n".join(f"{r['id']:>3}  {r['stance_diff']:+.2f}  {r['stance 3']['label']}" for r in sorted(responses, key=lambda r: r["stance_diff"])))


#### Word cloud based on stance 3, by sentence -------------------------
# same as the sentence-level VADER cloud, but each sentence is labeled by the model's stance
# instead of VADER's tone
# the model runs on every sentence (about 2 minutes), using the same labels as stance 3
stance_3_labels = ["pro graffiti", "anti graffiti", "neutral about graffiti"]
for row in responses:
    for sentence in row["sentences"]:
        result = classifier(sentence["text"], candidate_labels=stance_3_labels)
        sentence["stance"] = result["labels"][0]  # the most likely label

# show totals
for label in stance_3_labels:
    count = sum(s["stance"] == label for row in responses for s in row["sentences"])
    print(f"sentences {label}: {count}")

# the sentence sections above change these lists, so set them again to match the individual cloud
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "makes", "allows", "people", "way"}
skip_words = STOPWORDS | topic_words | extra_words

# split sentences into two groups using their stance label
# (neutral sentences are left out of both clouds)
groups = ["Pro graffiti", "Anti graffiti"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many sentences in each group use each word (once per sentence)
for row in responses:
    for sentence in row["sentences"]:
        if sentence["stance"] == "neutral about graffiti":
            continue
        group = "Pro graffiti" if sentence["stance"] == "pro graffiti" else "Anti graffiti"
        group_sizes[group] += 1
        words = {w.strip("'") for w in re.findall(r"[a-z']+", sentence["text"].lower())}
        group_counts[group].update(w for w in words if w and w not in skip_words)

# a word must be used in at least this many sentences to appear
min_sentences = {"Pro graffiti": 4, "Anti graffiti": 3}
group_colors = {"Pro graffiti": "#525252", "Anti graffiti": "#525252"}

# one cloud per group, pro on the left; word size shows how many sentences use it
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, group in zip(axes, groups):
    common_words = {
        word: n for word, n in group_counts[group].items()
        if n >= min_sentences[group]
    }
    cloud = WordCloud(
        width=700,
        height=600,
        background_color="white",
        margin=12,
        color_func=lambda *args, **kwargs: group_colors[group],
        prefer_horizontal=1.0,  # keep all words horizontal so they are easier to read
        random_state=42,  # keeps the layout the same each run
    ).generate_from_frequencies(common_words)
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

plt.tight_layout(rect=(0, 0, 1, 1))
plt.savefig("graffiti/graffiti_wordclouds_stance_sentence.png", dpi=200)  # save before show()
plt.show()


#### Word cloud based on stance 3, by sentence, with lemmas -------------------------
# same as the stance sentence cloud above, but words are counted by their lemma
# ("seeing" and "see" both count as "see"), using the pairs from the Lemmatization section
# same skip words and cutoffs as the no-lemma cloud, so lemmas are the only difference
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "makes", "allows", "people", "way", "see", "space"}
skip_words = STOPWORDS | topic_words | extra_words

# split sentences into two groups using their stance label
# (neutral sentences are left out of both clouds)
groups = ["Pro graffiti", "Anti graffiti"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many sentences in each group use each lemma (once per sentence)
for row in responses:
    for sentence in row["sentences"]:
        if sentence["stance"] == "neutral about graffiti":
            continue
        group = "Pro graffiti" if sentence["stance"] == "pro graffiti" else "Anti graffiti"
        group_sizes[group] += 1
        # drop a word if its original form or its lemma is on the skip list
        lemmas = {
            lemma for word, lemma in sentence["tokens"]
            if word not in skip_words and lemma not in skip_words
        }
        group_counts[group].update(lemmas)

# a word must be used in at least this many sentences to appear
min_sentences = {"Pro graffiti": 4, "Anti graffiti": 3}
group_colors = {"Pro graffiti": "#313131", "Anti graffiti": "#313131"}

# one cloud per group, pro on the left; word size shows how many sentences use it
fig, axes = plt.subplots(1, 2, figsize=(14, 6))
for ax, group in zip(axes, groups):
    common_words = {
        word: n for word, n in group_counts[group].items()
        if n >= min_sentences[group]
    }
    cloud = WordCloud(
        width=700,
        height=600,
        background_color="white",
        margin=24,
        color_func=lambda *args, **kwargs: group_colors[group],
        prefer_horizontal=1.0,  # keep all words horizontal so they are easier to read
        random_state=42,  # keeps the layout the same each run
    ).generate_from_frequencies(common_words)
    ax.imshow(cloud, interpolation="bilinear")
    ax.axis("off")

plt.tight_layout(rect=(0, 0, 1, 1))
plt.savefig("graffiti/graffiti_wordclouds_stance_sentence_lemma.png", dpi=200)  # save before show()
plt.show()
