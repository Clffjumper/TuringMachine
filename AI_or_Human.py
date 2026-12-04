"""
TURING ARENA - a Mind vs Model game that uses Google Gemini (Google AI Studio API key)
------------------------------------------------------------------------------------
Needs only Python 3 (no pip installs). Works in Google Colab, Jupyter or a terminal.

The API key is read from a SECRET named GEMINI_API_KEY:
  - Google Colab: click the key icon (Secrets) on the left, add GEMINI_API_KEY,
    paste your AI Studio key (starts with "AIza") and turn on Notebook access.
  - Terminal:  Windows (cmd):  set GEMINI_API_KEY=your_key_here
               Mac/Linux:      export GEMINI_API_KEY=your_key_here
If no secret is found, the program asks you to paste the key (input is hidden).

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
import time
import urllib.request
import urllib.error

# ----------------------------------------------------------------------
# Settings - change the model name here if Google retires it
# ----------------------------------------------------------------------
SECRET_NAME = "GEMINI_API_KEY"
GEMINI_MODEL = "gemini-3.5-flash-lite"   # fastest model; use "gemini-3.8-flash" for smarter but slower replies
RETRIES = 3        # how many times to try again if Gemini is busy
THINKING = "low"   # how much the AI thinks before answering: "minimal", "low", "medium" or "high"


# ----------------------------------------------------------------------
# Getting the API key from the secret
# ----------------------------------------------------------------------
def get_api_key():
    # 1. Google Colab secret
    try:
        from google.colab import userdata
        key = userdata.get(SECRET_NAME)
        if key:
            return key
    except Exception:
        pass
    # 2. Environment variable with the same name
    key = os.environ.get(SECRET_NAME)
    if key:
        return key
    # 3. Ask the user (hidden)
    return getpass.getpass("Paste your Google AI Studio API key (hidden): ")


# ----------------------------------------------------------------------
# Talking to Gemini (plain HTTP, no extra libraries)
# ----------------------------------------------------------------------
class AI:
    def __init__(self, api_key):
        self.key = api_key.strip()
        self.provider = "gemini"

    def ask(self, system, messages):
        """messages = [{"role": "user"/"assistant", "content": "..."}]"""
        print("   (AI is thinking...)", flush=True)
        last_error = ""
        for attempt in range(1, RETRIES + 1):
            try:
                return self._call(system, messages)
            except RuntimeError as e:
                last_error = str(e)
                # A wrong key or wrong model will never work, so stop straight away
                if "API error 400" in last_error or "API error 403" in last_error \
                        or "API error 404" in last_error:
                    raise
                if attempt < RETRIES:
                    wait = 3 * attempt
                    print(f"   (Gemini is busy, trying again in {wait} seconds...)", flush=True)
                    time.sleep(wait)
        raise RuntimeError(last_error)

    def _call(self, system, messages):
        try:
            return self._request(system, messages, THINKING)
        except RuntimeError as e:
            # If the model does not accept the thinking setting, ask again without it
            if "API error 400" in str(e) and "think" in str(e).lower():
                return self._request(system, messages, None)
            raise

    def _request(self, system, messages, thinking):
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{GEMINI_MODEL}:generateContent")
        headers = {"x-goog-api-key": self.key, "Content-Type": "application/json"}
        # Gemini calls the AI's role "model" instead of "assistant"
        contents = [{"role": "model" if m["role"] == "assistant" else "user",
                     "parts": [{"text": m["content"]}]} for m in messages]
        # No token limit. Thinking is kept "low" so answers are quick but still sensible
        body = {"system_instruction": {"parts": [{"text": system}]},
                "contents": contents}
        if thinking:
            body["generationConfig"] = {"thinkingConfig": {"thinkingLevel": thinking}}

        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req) as resp:   # no time limit
                data = json.loads(resp.read())
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="ignore")[:300]
            raise RuntimeError(f"API error {e.code}: {detail}") from None
        except Exception as e:
            raise RuntimeError(f"Network error: {e}") from None

        try:
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        except (KeyError, IndexError, TypeError):
            text = ""
        if not text:
            raise RuntimeError(f"Empty reply from Gemini: {json.dumps(data)[:300]}")
        return text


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
    key = get_api_key()
    if not key or not key.strip():
        print("No API key given. Exiting.")
        return
    ai = AI(key)
    print(f"Connected using GOOGLE GEMINI ({GEMINI_MODEL}).")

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
        except Exception as e:
            print(f"\nProblem talking to the AI: {e}")
            print("Check your API key (secret GEMINI_API_KEY), model name, internet connection and quota.")


if __name__ == "__main__":
    main()
