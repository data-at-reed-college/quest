library(tidyverse)
library(googlesheets4) 
library(tidytext) 
library(widyr)  

sheet_url <- "https://docs.google.com/spreadsheets/d/1be1KEJsIri1lXLm0DDXqPfOPV42hXFGg36i6JfYlOOk/edit?gid=0#gid=0"

raw_graffiti <- tibble(read_sheet(sheet_url, sheet = "Sheet1"))

# clean text  
graffiti <- raw_graffiti |>
  mutate(
    id = row_number(),words_before = str_count(response, "\\S+"),
    response = response |>
      str_replace_all("[’‘]", "'") |>  # straighten apostrophes to be how R likes
      str_squish()                 |>   # remove line breaks and extra spaces
      tolower(),
    words_after = str_count(response, "\\S+")
  )

sum(graffiti$words_before != graffiti$words_after)

graffiti <- graffiti |> select(-words_before, -words_after)

# tokenize words
graffiti_words <- graffiti |>
  select(id, response) |>
  unnest_tokens(word, response)


#### Sentiment ------------------------------------

# get sentiment words
# bing refers to a researcher's name, not the search engine
# read more: https://www.tidytextmining.com/sentiment
bing <-  get_sentiments("bing")
afinn <- get_sentiments("afinn")

# match to our words
graffiti_words <- graffiti_words |>
  left_join(bing, by = "word") |>
  left_join(afinn, by = "word")

# sentiment totals
summary <- graffiti_words |> 
  group_by(id) |>
  summarize(
    bing_pos = sum(sentiment == "positive", na.rm = TRUE),
    bing_neg = sum(sentiment == "negative", na.rm = TRUE),
    affin = sum(value, na.rm = TRUE),
    affin_total_match = sum(!is.na(value))
  )

graffiti <- graffiti |>
  left_join(summary, by = "id") |>
  mutate(net_bing = bing_pos - bing_neg,
    affin_percent = affin/affin_total_match) |>
  select(id, hand_score, net_bing, affin_percent, everything())

#### Frequency ------------------------------------
topic_words <- c("graffiti", "reed", "campus", "students")
word_counts <- graffiti |>
  select(id, response) |>
  unnest_tokens(word, response) |>
  anti_join(stop_words, by = "word") |>
  filter(!word %in% topic_words) |>
  group_by(word) |>
  summarize(responses = n_distinct(id), total = n()) |>
  arrange(desc(responses), desc(total))

# common two-word phrases 
bigram_counts <- graffiti |>
  select(id, response) |>
  unnest_tokens(bigram, response, token = "ngrams", n = 2) |>
  filter(!is.na(bigram)) |>
  separate(bigram, c("word1", "word2"), sep = " ") |>
  filter(!word1 %in% stop_words$word, !word2 %in% stop_words$word) |>
  unite(bigram, word1, word2, sep = " ") |>
  group_by(bigram) |>
  summarize(responses = n_distinct(id), total = n()) |>
  arrange(desc(responses), desc(total))

# sentiment of common words
word_counts <- word_counts |>
  left_join(bing, by = "word") |>
  left_join(afinn, by = "word")

#### Frequency ------------------------------------




write_csv(graffiti, "graffiti.csv")
