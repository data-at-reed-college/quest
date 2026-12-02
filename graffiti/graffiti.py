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

#### Sentiment ------------------------------------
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

#### Visualize ------------------------------------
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

#### Word cloud no lemma 
#### Word cloud ------------------------------------
# words to leave out: the package's list of common words (the, and, is, ...),
# the topic words, and filler words that show up in many responses
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "makes", "allows", "people", "way"}
skip_words = STOPWORDS | topic_words | extra_words

min_responses = {"Positive": 4, "Not positive": 2}

# split responses into two groups using the VADER label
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
plt.savefig("graffiti/graffiti_wordclouds.png", dpi=200)  # save before show()  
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

# tag and lemmatize every response
# keep each (word, lemma) pair, so stopwords can be removed using the original word
for row in responses:
    words = [w.strip("'") for w in re.findall(r"[a-z']+", row["clean"].lower())]
    words = [w for w in words if w]
    row["tokens"] = [
        (word, lemmatize_word(word, tag))
        for word, tag in nltk.pos_tag(words)
    ]

# see which words changed, and how often
changes = Counter(
    (word, lemma)
    for row in responses
    for word, lemma in row["tokens"]
    if word != lemma
)
print(changes.most_common(25))

#### Word cloud ------------------------------------
# words to leave out: the package's list of common words (the, and, is, ...),
# the topic words, and filler words that show up in many responses
topic_words = {"graffiti", "reed", "campus", "students", "student"}
extra_words = {"think", "people", "way", "see", "make"}
skip_words = STOPWORDS | topic_words | extra_words

# split responses into two groups using the VADER label
# (neutral is only one response, so it joins the negative ones)
groups = ["Positive", "Not positive"]
group_counts = {group: Counter() for group in groups}
group_sizes = {group: 0 for group in groups}

# count how many responses in each group use each word (once per response),
# counting the lemma ("seeing" and "see" both count as "see")
for row in responses:
    group = "Positive" if row["sentiment"] == "positive" else "Not positive"
    group_sizes[group] += 1
    # drop a word if its original form or its lemma is on the skip list
    lemmas = {
        lemma for word, lemma in row["tokens"]
        if word not in skip_words and lemma not in skip_words
    }
    group_counts[group].update(lemmas)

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
plt.savefig("graffiti/graffiti_wordclouds_lemma.png", dpi=200)  # save before show()  
plt.show()

