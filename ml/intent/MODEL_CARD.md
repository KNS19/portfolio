---
language: [th, en]
license: mit
base_model: FacebookAI/xlm-roberta-base
pipeline_tag: text-classification
tags: [intent-classification, thai, chatbot, rag]
---

# portfolio-intent-xlmr

Classifies a visitor's question on my portfolio site into one of 8 topics, so the chat only retrieves the profile section it needs before calling the LLM.

Labels: `about`, `skills`, `experience`, `education`, `projects`, `contact`, `greeting`, `off_topic`

## Data

Hand-written questions in Thai and English: 356 for training, 80 held out for testing (10 per label, written separately from the training set, no overlapping text).

## Training

Fine-tuned `xlm-roberta-base`, 20 epochs, learning rate 4e-05, batch size 16, max length 64, on a single RTX 2050.

## Results (held-out test set)

- Accuracy: 88.75%
- Macro F1: 88.84%

Confusion matrix (rows = true label, columns = predicted, same order as the rows):

| true \ pred | about | skills | experience | education | projects | contact | greeting | off_topic |
|---|---|---|---|---|---|---|---|---|
| about | 7 | 1 | 0 | 0 | 1 | 0 | 0 | 1 |
| skills | 0 | 10 | 0 | 0 | 0 | 0 | 0 | 0 |
| experience | 0 | 0 | 9 | 0 | 1 | 0 | 0 | 0 |
| education | 0 | 0 | 0 | 10 | 0 | 0 | 0 | 0 |
| projects | 0 | 2 | 0 | 0 | 7 | 0 | 0 | 1 |
| contact | 0 | 0 | 0 | 0 | 0 | 10 | 0 | 0 |
| greeting | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 0 |
| off_topic | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 8 |

## Known weaknesses

The test set is small (80 questions), so these numbers are rough. After the first run (82.5%) I added training examples for the topics it confused, written fresh rather than copied from the test set, but having looked at the test errors makes the final number somewhat optimistic. Most errors are questions about a project that mention a technology (e.g. "ResNet vs EfficientNet") being labelled `skills`, and a few personal-pitch questions labelled `off_topic`. In the site's chat, `off_topic` does not block the question: it is still sent to the LLM, which decides whether to decline.

## Use

```python
from transformers import pipeline
clf = pipeline("text-classification", model="KhanisonKNS/portfolio-intent-xlmr")
clf("มีผลงานอะไรบ้าง")  # [{'label': 'projects', 'score': 0.99}]
```
