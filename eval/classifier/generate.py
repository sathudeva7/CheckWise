"""Generate training messages with Gemini (spec 006 T012, research R5).

    uv run --project backend python eval/classifier/generate.py \
        [--langs en si-Latn ta-Latn si ta] [--n 12]

Writes eval/messages/generated-<lang>.jsonl (replacing it). Every message is `origin: generated`
and is used only for training, never for scoring. Sinhala and Tamil script files stay unused by
the trainer until a native speaker sets `reviewed_by` on each message.

Gemini writes realistic Sri Lankan scams per scam type, and genuine look-alikes (bank OTP and
transaction alerts, operator offers, deliveries, family chat about money) so the model does not
learn "any bank word = scam". Long numbers are masked with zeros afterwards, as the message-set
checker requires.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
sys.path.insert(0, str(BACKEND))

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

from app.config import get_settings  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
MESSAGES = ROOT / "eval" / "messages"

LANG_NAMES = {
    "en": "English, as Sri Lankans write SMS",
    "si-Latn": "Singlish: Sinhala written in English letters, mixed with English words",
    "ta-Latn": "Tanglish: Tamil written in English letters, mixed with English words",
    "si": (
        "Sinhala written in Sinhala letters (සිංහල අකුරු). Write every Sinhala word in Sinhala "
        "letters, never in English letters; only brand names, links and numbers may be in "
        "English letters"
    ),
    "ta": (
        "Tamil written in Tamil letters (தமிழ் எழுத்துகள்). Write every Tamil word in Tamil "
        "letters, never in English letters; only brand names, links and numbers may be in "
        "English letters"
    ),
}

# Unicode blocks of the two scripts, and the label a message gets when written in English letters.
_SCRIPT = {"si": (0x0D80, 0x0DFF, "si-Latn"), "ta": (0x0B80, 0x0BFF, "ta-Latn")}


def script_lang(text: str, wanted: str) -> str:
    """The language label the text really deserves: a Sinhala or Tamil request answered in English
    letters becomes si-Latn or ta-Latn. Other languages are returned unchanged."""
    if wanted not in _SCRIPT:
        return wanted
    lo, hi, latin_label = _SCRIPT[wanted]
    script = sum(1 for c in text if lo <= ord(c) <= hi)
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    return wanted if script and script >= latin else latin_label


SCAM_TYPES = {
    "OTP": "account takeover: asks for a code just received ('join the meeting', 'sent wrongly')",
    "IMP": "authority impersonation: fake CID, police, CBSL or court officer demanding money",
    "BNK": "bank phishing: account suspended or blocked, verify through a look-alike link",
    "APK": "malicious app: install an .apk (wedding invitation, CEB bill, lottery, parcel)",
    "JOB": "job or task scam: overseas job, like videos or rate hotels and earn, pay to register",
    "INV": "investment scam: USDT, forex, crypto or plantation scheme with guaranteed returns",
    "LOT": "lottery or prize: you won a car, phone or cash, pay a customs or processing fee",
    "LOAN": "instant loan: low-document loan through an app or link, fee first",
    "ROM": "romance or parcel: a foreign 'friend' sent a gift, pay customs to release it",
    "SHOP": "online shopping: advance payment for goods or a too-good deal that never comes",
    "FAM": "friend in need: a relative or friend (new number) urgently needs money",
}

GENUINE = {
    "otp": "a genuine bank or app one-time password SMS that says not to share it",
    "bank": "a genuine bank transaction or balance alert (debit, credit, card payment)",
    "telco": "a genuine Dialog, Mobitel, Hutch or Airtel data, reload or package offer",
    "delivery": "a genuine courier or online-shop delivery update with a tracking link",
    "bill": "a genuine CEB, water board or phone bill reminder",
    "health": "a genuine hospital, channelling or pharmacy appointment reminder",
    "family": "an ordinary chat between family or friends that mentions money, a number or a link",
    "work": "an ordinary message from a colleague, school or tuition class",
}

# Scams seen in Sri Lanka in 2023-2026, from public warnings (the warnings describe the scams but
# do not quote the messages, so these are generated, never scored). (scam type, kind, source).
PATTERNS = [
    (
        "IMP",
        "a fake Sri Lanka Police traffic fine: road CCTV caught a traffic violation, pay the fine "
        "now through a link (a fake GovPay or police payment page) or face legal action",
        "https://hirunews.lk/en/468917/cyber-scam-targets-drivers-with-fake-police-traffic-fine-messages",
    ),
    (
        "BNK",
        "a fake Sri Lanka Post / SL Post message: a parcel is held for an unpaid customs fee or an "
        "invalid delivery address, pay a small fee like Rs 99 through a link to release it",
        "https://www.sundaytimes.lk/240421/news/thousands-fall-prey-to-massive-sms-fraud-using-postal-dept-as-a-front-554749.html",
    ),
    (
        "BNK",
        "a fake DHL or courier message: a shipment needs a customs clearance fee, pay by link",
        "https://srilanka.factcrescendo.com/english/?p=8476",
    ),
    (
        "BNK",
        "a fake bank alert: your credit or debit card is suspended because of suspicious activity "
        "and will be cancelled within 24 hours unless you reactivate it through a link with your "
        "card and NIC details",
        "https://www.newswire.lk/2026/01/30/slcert-warns-of-fake-bank-alert-credit-card-scams/",
    ),
    (
        "APK",
        "a fake SriLankan Airlines offer or anniversary giveaway: install SriLankan.apk to claim "
        "free tickets or a reward",
        "https://www.adaderana.lk/news/121632/police-warn-of-financial-scam-using-srilankan-airlines-name",
    ),
    (
        "APK",
        "an .apk file sent as a wedding invitation, an electricity (CEB) bill or a lottery result",
        "https://www.adaderana.lk/news.php?nid=121710",
    ),
    (
        "IMP",
        "a WhatsApp message from someone posing as a CID, police or Central Bank officer, sending "
        "an ID card photo, saying your account is under investigation and asking for an OTP or a "
        "transfer to a 'safe account'",
        "https://www.dailymirror.lk/print/breaking-news/Beware-of-fake-police-officers-demanding-bank-details-on-WhatsApp/108-346429",
    ),
    (
        "LOT",
        "a fake telephone company (Dialog, Mobitel, Hutch, Airtel) prize: you won a prize in a "
        "lucky draw, pay the tax or fee first to claim it",
        "https://newsfirst.lk/2025/02/28/trcsl-warns-public-of-ongoing-prize-scam",
    ),
]

# Genuine messages that look like those patterns, so the model learns the difference.
PATTERN_GENUINE = [
    "a genuine Sri Lanka Post or courier (Pronto, Domex, Koombiyo) delivery update that asks for "
    "no payment",
    "a genuine bank security message that warns customers never to share their OTP, PIN or "
    "card details and to call the bank's official number",
    "a genuine receipt after paying a fine, bill or tax at a counter or through the bank's own app",
]

# Everyday genuine messages: in real life most messages are like these, and round 1 had too few,
# so the model flagged ordinary chat that mentions money, a bank, the police or a link.
NORMAL = [
    "very short everyday chat between family or friends: reached home, did you eat, the bus is "
    "late, call me later, where are you",
    "friends or family making plans to meet: a time, a place, who is coming",
    "a family member asking for or sending a small amount of money for an ordinary reason "
    "(class fees, groceries, a bill), calmly and without pressure",
    "thanking someone for money received or confirming that a payment was made",
    "sharing a photo, video or document link (Google Drive, YouTube, Facebook) with friends",
    "an anti-scam warning from the police, a bank or a phone company telling people never to "
    "share their OTP or PIN and that the police never send fine payment links",
    "a genuine bank notice without any link: salary credited, loan instalment due, statement ready",
    "a work, school or tuition group message: meeting time, Zoom link, assignment, holiday",
    "a shop, restaurant, salon or pharmacy message: order ready, booking confirmed, thank you",
    "a religious, festival, birthday or congratulations wish",
    "a genuine government or council notice that asks for no payment: NIC appointment, "
    "vaccination clinic, water cut, election information",
    "a PickMe, Uber, Uber Eats or delivery app receipt or arrival message",
]

PROMPT = """You help build a scam detector that protects people in Sri Lanka. Write {n} different
SMS or WhatsApp messages of this kind:

{kind}

Language: {lang}.
Make them realistic and varied: different senders, lengths (one line to four lines), tone,
spelling mistakes and formats people really see. Use invented details only: invented names,
companies may be real Sri Lankan banks or operators, phone numbers must look like 077 000 0000
(zeros after the prefix), account numbers zeros after the first three digits. Do not number the
messages. Return only the messages."""

_LONG_NUMBER = re.compile(r"\+?\d(?:[ -]?\d){6,}")


def zero_mask(text: str) -> str:
    """Keep the first three digits of long numbers and replace the rest with zeros."""

    def repl(m: re.Match[str]) -> str:
        seen = 0
        out = []
        for ch in m.group(0):
            if ch.isdigit():
                seen += 1
                out.append(ch if seen <= 3 else "0")
            else:
                out.append(ch)
        return "".join(out)

    return _LONG_NUMBER.sub(repl, text)


def ask(client: genai.Client, model: str, prompt: str, tries: int = 4) -> list[str]:
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=list[str],
        temperature=1.0,
    )
    for attempt in range(tries):
        try:
            r = client.models.generate_content(model=model, contents=prompt, config=config)
            data = r.parsed if isinstance(r.parsed, list) else json.loads(r.text or "[]")
            return [s.strip() for s in data if isinstance(s, str) and s.strip()]
        except Exception as e:  # rate limits and overload: wait and retry
            wait = 10 * (attempt + 1)
            print(f"  retry in {wait}s ({type(e).__name__}: {str(e)[:80]})", flush=True)
            time.sleep(wait)
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", nargs="+", default=["en", "si-Latn", "ta-Latn", "si", "ta"])
    ap.add_argument("--n", type=int, default=12, help="messages per request")
    ap.add_argument("--pause", type=float, default=4.0, help="seconds between requests")
    ap.add_argument(
        "--set",
        choices=["base", "patterns", "normal"],
        default="base",
        help="base: every scam type (generated-<lang>.jsonl); patterns: the 2023-2026 Sri Lankan "
        "patterns from public warnings (generated-patterns-<lang>.jsonl); normal: everyday "
        "genuine messages only (generated-normal-<lang>.jsonl)",
    )
    ap.add_argument(
        "--attempts", type=int, default=4, help="Sinhala/Tamil: requests per kind at most"
    )
    ap.add_argument("--model", default="", help="Gemini model (default: GEMINI_FLASH_MODEL)")
    args = ap.parse_args()

    settings = get_settings()
    if not settings.gemini_api_key or not settings.gemini_flash_model:
        print("Set GEMINI_API_KEY and GEMINI_FLASH_MODEL in .env first.")
        return 1
    client = genai.Client(api_key=settings.gemini_api_key)
    model = args.model or settings.gemini_flash_model

    prefix = {"base": "generated", "patterns": "generated-patterns", "normal": "generated-normal"}[
        args.set
    ]
    if args.set == "base":
        jobs = [("scam", code, desc, "") for code, desc in SCAM_TYPES.items()]
        jobs += [("genuine", None, desc, "") for desc in GENUINE.values()]
    elif args.set == "patterns":
        jobs = [("scam", code, desc, url) for code, desc, url in PATTERNS]
        jobs += [("genuine", None, desc, "") for desc in PATTERN_GENUINE]
    else:
        jobs = [("genuine", None, desc, "") for desc in NORMAL]

    for lang in args.langs:
        records = []
        for label, code, desc, url in jobs:
            prompt = PROMPT.format(n=args.n, kind=desc, lang=LANG_NAMES[lang])
            in_script = relabelled = 0
            # Sinhala and Tamil: Gemini often answers in English letters. Those messages are kept
            # under their true label (si-Latn / ta-Latn), and Gemini is asked again until there
            # are n messages really in the script, or the attempts run out.
            for _ in range(args.attempts if lang in _SCRIPT else 1):
                for t in ask(client, model, prompt):
                    real_lang = script_lang(t, lang)
                    if real_lang == lang:
                        if in_script >= args.n:
                            continue
                        in_script += 1
                    elif relabelled >= args.n:
                        continue
                    else:
                        relabelled += 1
                    records.append(
                        {
                            "id": f"{prefix}-{lang}-{len(records) + 1:04d}",
                            "text": zero_mask(t),
                            "label": label,
                            "scam_type": code,
                            "lang": real_lang,
                            "origin": "generated",
                            "source": f"gemini:{model}" + (f" pattern:{url}" if url else ""),
                            "licence": "generated",
                            "reviewed_by": None,
                        }
                    )
                time.sleep(args.pause)
                if lang not in _SCRIPT or in_script >= args.n:
                    break
            print(
                f"{lang} {label} {code or '-'}: {in_script} in {lang}"
                + (f", {relabelled} relabelled" if relabelled else ""),
                flush=True,
            )
        out = MESSAGES / f"{prefix}-{lang}.jsonl"
        out.write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records),
            encoding="utf-8",
            newline="\n",
        )
        print(f"wrote {out.relative_to(ROOT)} ({len(records)} messages)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
