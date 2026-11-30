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
    "si": "Sinhala script (සිංහල), with the English words Sri Lankans normally mix in",
    "ta": "Tamil script (தமிழ்), with the English words Sri Lankan Tamils normally mix in",
}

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
        choices=["base", "patterns"],
        default="base",
        help="base: every scam type (generated-<lang>.jsonl); patterns: the 2023-2026 Sri Lankan "
        "patterns from public warnings (generated-patterns-<lang>.jsonl)",
    )
    args = ap.parse_args()

    settings = get_settings()
    if not settings.gemini_api_key or not settings.gemini_flash_model:
        print("Set GEMINI_API_KEY and GEMINI_FLASH_MODEL in .env first.")
        return 1
    client = genai.Client(api_key=settings.gemini_api_key)
    model = settings.gemini_flash_model

    prefix = "generated" if args.set == "base" else "generated-patterns"
    if args.set == "base":
        jobs = [("scam", code, desc, "") for code, desc in SCAM_TYPES.items()]
        jobs += [("genuine", None, desc, "") for desc in GENUINE.values()]
    else:
        jobs = [("scam", code, desc, url) for code, desc, url in PATTERNS]
        jobs += [("genuine", None, desc, "") for desc in PATTERN_GENUINE]

    for lang in args.langs:
        records = []
        for label, code, desc, url in jobs:
            prompt = PROMPT.format(n=args.n, kind=desc, lang=LANG_NAMES[lang])
            texts = ask(client, model, prompt)
            for t in texts:
                records.append(
                    {
                        "id": f"{prefix}-{lang}-{len(records) + 1:04d}",
                        "text": zero_mask(t),
                        "label": label,
                        "scam_type": code,
                        "lang": lang,
                        "origin": "generated",
                        "source": f"gemini:{model}" + (f" pattern:{url}" if url else ""),
                        "licence": "generated",
                        "reviewed_by": None,
                    }
                )
            print(f"{lang} {label} {code or '-'}: {len(texts)} messages", flush=True)
            time.sleep(args.pause)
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
