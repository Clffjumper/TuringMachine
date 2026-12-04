"""
TURING ARENA - a Mind vs Model game that uses a real AI through an API key
------------------------------------------------------------------------
Needs only Python 3 (no pip installs). Works in a terminal or in Jupyter.

Supports:
  - Anthropic (Claude)  -> key starts with "sk-ant-"
  - OpenAI   (GPT)      -> key starts with "sk-"

Set your key before running (recommended, so it is not shown on the projector):
  Windows (cmd):   set AI_API_KEY=your_key_here
  Mac/Linux:       export AI_API_KEY=your_key_here
or just paste it when the program asks (input is hidden).

GAMES
  1. Reverse Turing Test  - the AI is the judge. Convince it you are HUMAN.
  2. Who's Behind the Curtain? - chat with a hidden partner: real AI or a simple rule-bot?
  3. Imitation Game       - you and the AI answer the same question; the class guesses who is human.
"""

import getpass
import json
import os
import random
import re
import urllib.request
import urllib.error

# ----------------------------------------------------------------------
# Settings - change the model names here if your account uses different ones
# ----------------------------------------------------------------------
ANTHROPIC_MODEL = "claude-sonnet-5-5"
OPENAI_MODEL = "gpt-4o-mini"
MAX_TOKENS = 300


# ----------------------------------------------------------------------
# Talking to the AI (plain HTTP, no extra libraries)
# ----------------------------------------------------------------------
class AI:
    def __init__(self, api_key):
        self.key = api_key.strip()
        self.provider = "anthropic" if self.key.startswith("sk-ant-") else "openai"

    def ask(self, system, messages):
        """messages = [{"role": "user"/"assistant", "content": "..."}]"""
        if self.provider == "anthropic":
            url = "https://api.anthropic.com/v1/messages"
            headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01",
                       "content-type": "application/json"}
            body = {"model": ANTHROPIC_MODEL, "max_tokens": MAX_TOKENS,
                    "system": system, "messages": messages}
        else:
            url = "https://api.openai.com/v1/chat/completions"
            headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
            body = {"model": OPENAI_MODEL, "max_tokens": MAX_TOKENS,
                    "messages": [{"role": "system", "content": system}] + messages}

        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="ignore")[:300]
            raise RuntimeError(f"API error {e.code}: {detail}") from None
        except urllib.error.URLError as e:
            raise RuntimeError(f"Network error: {e.reason}") from None

        if self.provider == "anthropic":
            return "".join(block.get("text", "") for block in data["content"]).strip()
        return data["choices"][0]["message"]["content"].strip()


# ----------------------------------------------------------------------
# A simple rule-based bot (the "Model" with no understanding)
# ----------------------------------------------------------------------
RULES = [
    (r"\bi feel (.*)", ["Why do you feel {0}?"]),
    (r"\bi am (.*)", ["How long have you been {0}?"]),
    (r"\b(exam|test|marks)\b", ["Exams are stressful na. Which subject?"]),
    (r"\b(bot|machine|ai|robot)\b", ["Why do you think I am a machine?"]),
    (r"\b(hi|hello|hey)\b", ["Hi! What's up?"]),
    (r"\?$", ["Why do you ask?", "What do you think?"]),
]
DEFAULTS = ["Tell me more.", "Hmm, interesting. Go on.", "Why is that?"]
SWAP = {"i": "you", "me": "you", "my": "your", "am": "are", "you": "I", "your": "my"}


def rule_bot(message):
    msg = message.lower().strip()
    for pattern, replies in RULES:
        m = re.search(pattern, msg)
        if m:
            groups = [" ".join(SWAP.get(w, w) for w in g.split()) for g in m.groups()]
            return random.choice(replies).format(*groups)
    return random.choice(DEFAULTS)


# ----------------------------------------------------------------------
# GAME 1: Reverse Turing Test - the AI judges YOU
# ----------------------------------------------------------------------
JUDGE_PROMPT = """You are the judge in a Reverse Turing Test game in an engineering college classroom.
You are chatting with someone who may be a HUMAN or an AI pretending to be human.
Ask exactly one short, clever question at a time (max 25 words) that would help you tell
humans from machines: personal experiences, feelings, humour, typos, local details, opinions.
Keep it friendly and suitable for students. Do not reveal your guess until asked for the verdict."""

VERDICT_PROMPT = """Based on the whole conversation, give your verdict in EXACTLY this format:
VERDICT: HUMAN or MACHINE
CONFIDENCE: a number from 0 to 100
REASON: one or two short sentences explaining the clues you used."""


def reverse_turing_test(ai, rounds=4):
    print("\n" + "=" * 60)
    print(" GAME 1: REVERSE TURING TEST")
    print(" The AI will ask you questions. Convince it you are HUMAN!")
    print(" (Challenge mode: try to convince it you are a MACHINE instead.)")
    print("=" * 60)
    messages = [{"role": "user", "content": "Start the game. Ask your first question."}]
    for r in range(1, rounds + 1):
        question = ai.ask(JUDGE_PROMPT, messages)
        print(f"\nAI Judge (Q{r}/{rounds}): {question}")
        answer = input("You: ").strip() or "(no answer)"
        messages += [{"role": "assistant", "content": question},
                     {"role": "user", "content": answer}]

    messages[-1]["content"] += "\n\n" + VERDICT_PROMPT
    verdict = ai.ask(JUDGE_PROMPT, messages)
    print("\n" + "-" * 60)
    print(verdict)
    print("-" * 60)
    print("Discuss: what clues did the AI use? Are those really signs of a mind?")


# ----------------------------------------------------------------------
# GAME 2: Who's Behind the Curtain? - real AI or rule-bot?
# ----------------------------------------------------------------------
STUDENT_PERSONA = """You are pretending to be a real 2nd-year engineering student in India chatting
on WhatsApp. Reply casually in 1-2 short sentences, lowercase is fine, use a little Indian
English slang (like 'na', 'yaar', 'bro') occasionally, and make a small typo now and then.
Never admit you are an AI. Keep everything friendly and suitable for a classroom."""


def behind_the_curtain(ai, turns=5):
    partner = random.choice(["AI", "RULE-BOT"])
    print("\n" + "=" * 60)
    print(" GAME 2: WHO'S BEHIND THE CURTAIN?")
    print(f" Chat {turns} times with a hidden partner.")
    print(" It is either a real AI pretending to be a student, or a simple rule-bot.")
    print("=" * 60)
    history = []
    for t in range(1, turns + 1):
        msg = input(f"\nYou ({t}/{turns}): ").strip() or "hi"
        if partner == "AI":
            history.append({"role": "user", "content": msg})
            reply = ai.ask(STUDENT_PERSONA, history)
            history.append({"role": "assistant", "content": reply})
        else:
            reply = rule_bot(msg)
        print(f"Partner: {reply}")

    guess = input("\nYour guess - AI or RULE-BOT? (a/r): ").strip().lower()
    guessed = "AI" if guess.startswith("a") else "RULE-BOT"
    print(f"\nIt was the {partner}! " + ("You got it right." if guessed == partner else "You were fooled!"))
    if partner == "RULE-BOT":
        print("The rule-bot only matched keywords. If it felt real, that says a lot about us!")
    else:
        print("The AI predicted likely words from huge amounts of text. Did it understand you?")


# ----------------------------------------------------------------------
# GAME 3: Imitation Game - class votes: which answer is human?
# ----------------------------------------------------------------------
QUESTIONS = [
    "Describe your worst exam day in two lines.",
    "What does Monday morning feel like?",
    "Write a two-line poem about the college canteen.",
    "What would you do if you found Rs 500 on the road?",
    "Explain a Turing Machine to your grandmother in one line.",
    "What is the most annoying thing about online classes?",
]
IMITATE_PROMPT = """You are pretending to be a 2nd-year engineering student in India answering a question
in a classroom game. Answer in 1-2 short, natural, slightly imperfect sentences, like a real
student typing quickly. Never mention being an AI. Keep it classroom-friendly."""


def imitation_game(ai, rounds=3):
    print("\n" + "=" * 60)
    print(" GAME 3: THE IMITATION GAME")
    print(" A student and the AI answer the same question.")
    print(" The class sees both answers (shuffled) and votes: which one is HUMAN?")
    print("=" * 60)
    ai_score = 0
    for r, q in enumerate(random.sample(QUESTIONS, rounds), 1):
        print(f"\nRound {r}: {q}")
        human = getpass.getpass("Student, type your answer (hidden from the class): ").strip()
        machine = ai.ask(IMITATE_PROMPT, [{"role": "user", "content": q}])
        answers = [("HUMAN", human or "(no answer)"), ("AI", machine)]
        random.shuffle(answers)
        print(f"\n  Answer A: {answers[0][1]}\n  Answer B: {answers[1][1]}")
        vote = input("\nClass vote - which is HUMAN? (A/B): ").strip().upper()
        human_slot = "A" if answers[0][0] == "HUMAN" else "B"
        if vote == human_slot:
            print("Correct! The class spotted the human.")
        else:
            ai_score += 1
            print(f"Fooled! The human was answer {human_slot}.")
    print(f"\nThe AI fooled the class {ai_score} out of {rounds} times.")
    print("Turing's question: if we can't tell the difference, does the difference matter?")


# ----------------------------------------------------------------------
def main():
    key = os.environ.get("AI_API_KEY") or getpass.getpass("Paste your API key (hidden): ")
    if not key.strip():
        print("No API key given. Exiting.")
        return
    ai = AI(key)
    print(f"Connected using {ai.provider.upper()}.")

    while True:
        print("\nChoose a game:\n  1 - Reverse Turing Test (AI judges you)\n"
              "  2 - Who's Behind the Curtain? (AI or rule-bot)\n"
              "  3 - Imitation Game (class votes)\n  q - Quit")
        choice = input("> ").strip().lower()
        try:
            if choice == "1":
                reverse_turing_test(ai)
            elif choice == "2":
                behind_the_curtain(ai)
            elif choice == "3":
                imitation_game(ai)
            elif choice == "q":
                print("Thanks for playing Turing Arena!")
                break
        except RuntimeError as e:
            print(f"\nProblem talking to the AI: {e}")
            print("Check your API key, model name, internet connection and account credit.")


if __name__ == "__main__":
    main()
