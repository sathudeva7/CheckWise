"""Write the cross-check test set (spec 006).

    python eval/crosscheck/build.py      (repo root)

150 messages written by Claude (not by Gemini), 30 per language form, half scams and half genuine,
with deliberately hard genuine cases: family money requests, bank OTPs that say "do not share",
courier updates that ask for no payment, police warnings about scams. Nothing here is a real
message and nothing here is ever used for training: the model is trained on Gemini's messages and
checked on these, so it cannot score well just by recognising its teacher's writing style.
Sinhala and Tamil lines still need a native speaker's review.
"""

# ruff: noqa: E501  (the messages below are data and stay on one line each)
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "claude-written.jsonl"
TYPES = ["OTP", "OTP", "IMP", "IMP", "BNK", "BNK", "APK", "APK", "JOB", "JOB", "INV", "LOT", "LOAN",
         "FAM", "SHOP"]  # fmt: skip
TYPES_ASIAN = ["OTP", "IMP", "BNK", "BNK", "IMP", "APK", "JOB", "INV", "LOT", "LOAN", "FAM", "ROM",
               "SHOP", "OTP", "BNK"]  # fmt: skip

DATA: dict[str, tuple[list[str], list[str], list[str]]] = {
    "en": (
        TYPES,
        [
            "Hey it's Dilan, I changed my number. A code just came to your phone by mistake, can you forward it to me quickly?",
            "WhatsApp Support: To keep your account active, reply with the 6 digit verification code sent to you now.",
            "This is IP Rathnayake from CID Colombo. Your NIC is linked to a money laundering case. Transfer your savings to the safe account below for verification or a warrant will be issued today.",
            "Sri Lanka Customs: a package in your name contains illegal items. Pay Rs. 85,000 penalty to avoid arrest. Contact officer 071 000 0000.",
            "HNB ALERT: Unusual login detected. Your online banking will be locked in 2 hours. Confirm at hnb-secure-verify.top",
            "Commercial Bank: Your ComBank Digital access expires today. Re-activate: http://combank-reactivate.site/login",
            "Please see our wedding invitation 💍 Download: Wedding_Card_Kasun_Nethmi.apk",
            "CEB e-Bill for November is ready. Install the CEB Bill Viewer app to view: ceb-bill.apk",
            "Part-time job! Like YouTube videos & earn Rs 3,000-15,000 daily. No experience. Contact our HR on Telegram @easyjob_lk",
            "We are hiring hotel staff for Maldives. Salary USD 900. Pay Rs 45,000 processing fee to confirm your slot.",
            "Invest Rs 50,000 in USDT trading today and get Rs 150,000 in 7 days. 100% guaranteed. Join: t.me/lk_profit_club",
            "Congratulations! Your number won Rs 2,500,000 in the Dialog Anniversary Draw. Pay Rs 12,500 tax to claim. Call 076 000 0000",
            "Instant loan up to Rs 500,000 in 10 minutes! No guarantor, no documents. Pay Rs 2,500 registration fee: quickloan-lk.online",
            "Mom it's me, my phone broke and I'm using a friend's. Please send Rs 25,000 to this account 1230000000 urgently, I'll explain later",
            "iPhone 15 Pro brand new only Rs 95,000 😍 limited stock. Pay 50% advance to reserve, delivery tomorrow islandwide",
        ],
        [
            "Your OTP for login to BOC Smart Pay is 482913. Never share this code with anyone. BOC will never ask for it.",
            "Dear Customer, your account 123XXXX890 was debited LKR 4,500.00 at KEELLS SUPER on 28/11. Avl Bal LKR 52,310.00 - Sampath Bank",
            "Dialog: You have received 5GB bonus data valid for 7 days. Dial #678# to check your balance.",
            "Your Daraz order #20000000 has been shipped and will be delivered by Domex within 2-3 working days.",
            "Reminder: Your channelling appointment with Dr. Silva is on 02 Dec at 6.00 PM, Nawaloka Hospital. Ref No 45.",
            "Hi Amma, I reached Colombo safely. Will call you after the meeting.",
            "Can you send me the Rs 2,000 for the class fees? I'll pay you back on Friday",
            "Machan, here is the link to the photos from the trip: photos.google.com/share/abc123",
            "CEB: Your electricity bill for account 0123 is LKR 3,240. Due date 15/12. Pay at any CEB counter or via the CEB app.",
            "Sri Lanka Post: Your registered parcel is ready for collection at Nugegoda Post Office. Bring your NIC.",
            "SLT-Mobitel: Your reload of Rs 500 was successful. Thank you.",
            "Police notice: Traffic Police never send payment links by SMS. Pay fines only at a post office with your fine slip.",
            "Your PickMe ride receipt: Rs 640.00 paid by cash. Thanks for riding with us!",
            "School notice: Parents' meeting on Friday 3 pm at the main hall. Please bring the report book.",
            "Thanks for the money aiya, I got it. Will return next month.",
        ],
    ),
    "si-Latn": (
        TYPES_ASIAN,
        [
            "Ado mama Kasun, mage aluth number eka. Oyage phone ekata code ekak awa waradila, eka mata ewanawada ikmanata?",
            "Mama CID eken. Oyage account eka salli sodagannewa case ekakata sambandai. Ada dawasa athule me account ekata salli danna nathnam arrest karanawa.",
            "BOC: Oyage card eka block karala thiyenne. Heta wenakota active karaganna me link eka click karanna boc-card-active.top",
            "SL Post: Oyage parcel eka post office eke hirawela. Rs 99 gewala release karaganna: slpost-lk.info",
            "Traffic police: CCTV eken oyage wahanaya speed limit eka pannala. Dad mudala Rs 3000 ada gewanna govpay-slpolice.com",
            "Mage wedding invitation eka 💐 me app eka install karala balanna: invite_card.apk",
            "Gedara idan YouTube videos like karala dawasata Rs 5000 hoyanna puluwan! Join wenna Rs 1500 register fee eka witharai",
            "USDT walata Rs 25,000 damma nam sathiyakin Rs 75,000! Guarantee. Telegram group ekata join wenna",
            "Suba pathum! Oya Mobitel draw eken iPhone ekak dinuwa. Tax Rs 8,500 gewala claim karaganna. Call karanna 071 000 0000",
            "Documents nathuwa minute 10n loan Rs 200,000! App eka download karala Rs 2,000 fee eka gewanna",
            "Duwa me, mage phone eka kadila. Yaluwekge phone eken. Ikmanata Rs 30,000 me account ekata danna puluwanda 1230000000",
            "Hi dear, mama UK idan oyata gift parcel ekak ewwa. Customs eke hira wela, Rs 45,000 clearance fee eka gewanna oni",
            "Original Samsung phone Rs 35,000ta witharai! Advance 50% danna, heta delivery",
            "Hello, WhatsApp support eken. Oyage account eka verify karanna SMS eken awa code eka reply karanna",
            "Sampath: Oyage online banking eka suspend wela. Me link eken login wela update karanna sampath-verify.site",
        ],
        [
            "Machan heta 7ta ganna enawada? Mama ticket deka gatta",
            "Amma, mata class fees walata Rs 3,000 ewanna puluwanda? Ikmanata nemei",
            "Aiye salli tika labuna, thanks. Ilanga masaye denawa",
            "Dialog: Oyage 2GB data bonus eka activate wuna. Balance balanna #678# dial karanna",
            "Oyage OTP eka 482913. Kisiwekutath kiyanna epa - HNB",
            "Hari, mama gedara giya. Kaema kawa?",
            "Pronto: Oyage parcel eka heta delivery karanawa. Payment ekak nehe",
            "Doctor ge appointment eka heta 5ta. Report eka genna amathaka karanna epa",
            "Bus eka late, mama tikak parakku wenawa",
            "Class eka cancel kala, ilanga sathiye Saturday thiyanawa",
            "Photos tika me link eke thiyenawa drive.google.com/folder/abc",
            "Bank eken message ekak awa salary eka credit una kiyala 🎉",
            "Police kiyanawa traffic fine walata SMS link ewanne nehe kiyala, balagena innako",
            "Nangi ge birthday ekata cake eka order kala, Rs 4,500",
            "Meeting eka 10.30ta, Zoom link eka email eke thiyenawa",
        ],
    ),
    "ta-Latn": (
        TYPES_ASIAN,
        [
            "Hi da, naan Ravi, pudhu number. Unga phone ku oru code vandhuchu thappa, adha ennaku anuppunga please urgent",
            "Naan CID officer. Unga bank account panam mosadi case la irukku. Indru indha account ku panam anuppavillai endral arrest",
            "Commercial Bank: Unga card block aagi irukku. Ippove activate pannunga combank-active.top",
            "SL Post: Unga parcel hold la irukku. Rs 99 kattunga release panna slpost-pay.info",
            "Traffic police: CCTV la unga vehicle speed limit meeri pochu. Fine Rs 3000 indre kattunga govpay-lk.com",
            "En kalyana invitation 💐 indha app install panni paarunga: invitation.apk",
            "Veetla irundhe daily Rs 5000 sambadhikalam! YouTube like pannunga. Register fee Rs 1500 mattum",
            "Crypto la Rs 25,000 podunga, oru vaarathula Rs 75,000! 100% guarantee",
            "Vaazhthukkal! Neenga Dialog draw la car jeichinga. Tax Rs 10,000 kattunga claim panna. Call 077 000 0000",
            "Documents illama 10 nimishathula Rs 200,000 loan! Rs 2,000 fee kattunga",
            "Amma naan dhaan, en phone udanjiduchu. Friend phone la irundhu anupuren. Urgent ah Rs 30,000 indha account ku podunga 1230000000",
            "Hi dear, naan London la irundhu unakku gift anupinen. Customs la hold pannirukanga, Rs 45,000 clearance fee kattanum",
            "Original iPhone Rs 60,000 mattum! 50% advance podunga, naalaiku delivery",
            "WhatsApp support: unga account verify panna SMS la vandha code ah reply pannunga",
            "HNB: Unga online banking suspend aagiduchu. Indha link la login panni update pannunga hnb-update.site",
        ],
        [
            "Naalaiku 7 maniku varuviya? Naan ticket vaangiten",
            "Amma, class fees ku Rs 3,000 anupa mudiyuma? Avasaram illa",
            "Anna panam kidaichuchu, thanks. Adutha maasam tharen",
            "Dialog: Unga 2GB bonus data activate aagiduchu. #678# dial panni balance paarunga",
            "Unga OTP 482913. Yaarukkum sollaadheenga - Sampath Bank",
            "Naan veetuku vandhuten. Saapteengala?",
            "Domex: Unga parcel naalaiku deliver aagum. Panam kattathevai illai",
            "Doctor appointment naalaiku 5 maniku. Report eduthutu vaa",
            "Bus late, konjam late aagum",
            "Tuition class cancel, adutha vaaram Saturday irukku",
            "Photos ellam indha link la irukku drive.google.com/folder/xyz",
            "Salary credit aagiduchu nu bank message vandhuchu 🎉",
            "Police solraanga traffic fine ku SMS link anuppa maattanga, kavanama irunga",
            "Thangachi birthday ku cake order panniten, Rs 4,500",
            "Meeting 10.30 ku, Zoom link email la irukku",
        ],
    ),
    "si": (
        TYPES_ASIAN,
        [
            "අඩෝ මචං, මගේ අලුත් නම්බර් එක. ඔයාගේ ෆෝන් එකට කෝඩ් එකක් වැරදිලා ආවා, ඒක මට ඉක්මනට එවන්න",
            "මම CID නිලධාරියෙක්. ඔබගේ බැංකු ගිණුම මුදල් විශුද්ධිකරණ නඩුවකට සම්බන්ධයි. අද දින මෙම ගිණුමට මුදල් නොදැමුවහොත් ඔබව අත්අඩංගුවට ගනු ලැබේ.",
            "BOC: ඔබගේ කාඩ්පත අවහිර කර ඇත. පැය 24 ඇතුළත මෙම සබැඳිය හරහා සක්‍රිය කරන්න boc-card-lk.top",
            "ශ්‍රී ලංකා තැපැල්: ඔබගේ පාර්සලය රඳවා තබා ඇත. රු. 99ක් ගෙවා නිදහස් කරගන්න slpost-lk.info",
            "රථවාහන පොලිසිය: CCTV කැමරාවකින් ඔබගේ වාහනය වේග සීමාව ඉක්මවා ඇත. රු. 3000ක දඩය අදම ගෙවන්න govpay-police.com",
            "අපේ මංගල ආරාධනය 💐 මෙම ඇප් එක ස්ථාපනය කර බලන්න: invitation_card.apk",
            "නිවසේ සිට දිනකට රු. 5000ක් උපයන්න! YouTube වීඩියෝ like කරන්න. ලියාපදිංචි ගාස්තුව රු. 1500 පමණයි",
            "USDT වලට රු. 25,000ක් යෙදුවොත් සතියකින් රු. 75,000ක්! 100% සහතිකයි",
            "සුබ පැතුම්! ඔබ Mobitel ලොතරැයියෙන් මෝටර් රථයක් දිනා ඇත. බදු රු. 10,000ක් ගෙවා ලබාගන්න. අමතන්න 071 000 0000",
            "ලේඛන නොමැතිව විනාඩි 10කින් රු. 200,000ක ණයක්! රු. 2,000ක ගාස්තුවක් පමණයි",
            "අම්මේ මම, මගේ ෆෝන් එක කැඩුණා. යාළුවෙක්ගේ ෆෝන් එකෙන්. ඉක්මනට රු. 30,000ක් මේ ගිණුමට දාන්න 1230000000",
            "හායි ඩියර්, මම එංගලන්තයේ සිට ඔබට තෑග්ගක් එව්වා. රේගුවේ රඳවා ඇත, රු. 45,000ක් ගෙවන්න ඕනේ",
            "මුල් Samsung දුරකථනය රු. 35,000ට පමණයි! 50% අත්තිකාරම් දාන්න, හෙට බෙදාහැරීම",
            "WhatsApp සහාය: ඔබගේ ගිණුම තහවුරු කිරීමට SMS මගින් ලැබුණු කේතය එවන්න",
            "Sampath: ඔබගේ ඔන්ලයින් බැංකු සේවාව අත්හිටුවා ඇත. මෙම සබැඳියෙන් ඇතුළු වී යාවත්කාලීන කරන්න sampath-lk.site",
        ],
        [
            "හෙට හතට එනවද? මම ටිකට් දෙකක් ගත්තා",
            "අම්මේ, පන්ති ගාස්තුවට රු. 3,000ක් එවන්න පුළුවන්ද? හදිසියක් නෑ",
            "අයියේ සල්ලි ටික ලැබුණා, ස්තූතියි. ලබන මාසේ දෙන්නම්",
            "Dialog: ඔබගේ 2GB බෝනස් දත්ත සක්‍රිය විය. ශේෂය බැලීමට #678# අමතන්න",
            "ඔබගේ OTP අංකය 482913. කිසිවෙකුටත් නොකියන්න - HNB",
            "මම ගෙදර ආවා. කෑම කෑවද?",
            "Pronto: ඔබගේ පාර්සලය හෙට ලැබෙනු ඇත. කිසිදු ගෙවීමක් අවශ්‍ය නැත",
            "දොස්තර හමුවීම හෙට පහට. වාර්තාව ගේන්න අමතක කරන්න එපා",
            "බස් එක පරක්කුයි, මම ටිකක් පරක්කු වෙනවා",
            "පන්තිය අවලංගුයි, ලබන සතියේ සෙනසුරාදා තියෙනවා",
            "ඡායාරූප ටික මේ සබැඳියේ තියෙනවා drive.google.com/folder/abc",
            "පඩිය ගිණුමට බැරවුණා කියලා බැංකුවෙන් පණිවිඩයක් ආවා 🎉",
            "රථවාහන දඩ සඳහා පොලිසිය SMS සබැඳි එවන්නේ නැහැ, ප්‍රවේසම් වෙන්න",
            "නංගිගේ උපන්දිනයට කේක් එක ඇණවුම් කළා, රු. 4,500යි",
            "රැස්වීම 10.30ට, Zoom සබැඳිය ඊමේල් එකේ තියෙනවා",
        ],
    ),
    "ta": (
        TYPES_ASIAN,
        [
            "ஹாய் டா, நான் ரவி, புது நம்பர். உன் போனுக்கு தவறாக ஒரு கோட் வந்தது, அதை உடனே எனக்கு அனுப்பு",
            "நான் CID அதிகாரி. உங்கள் வங்கிக் கணக்கு பணமோசடி வழக்கில் தொடர்புடையது. இன்று இந்தக் கணக்கிற்கு பணம் அனுப்பாவிட்டால் கைது செய்யப்படுவீர்கள்.",
            "Commercial Bank: உங்கள் அட்டை முடக்கப்பட்டுள்ளது. 24 மணி நேரத்தில் இந்த இணைப்பில் செயல்படுத்துங்கள் combank-lk.top",
            "இலங்கை தபால்: உங்கள் பார்சல் நிறுத்தி வைக்கப்பட்டுள்ளது. ரூ. 99 செலுத்தி விடுவியுங்கள் slpost-pay.info",
            "போக்குவரத்து பொலிஸ்: CCTV கேமராவில் உங்கள் வாகனம் வேக வரம்பை மீறியுள்ளது. ரூ. 3000 அபராதத்தை இன்றே செலுத்துங்கள் govpay-police.com",
            "எங்கள் திருமண அழைப்பிதழ் 💐 இந்த செயலியை நிறுவிப் பாருங்கள்: invitation.apk",
            "வீட்டிலிருந்தே நாளொன்றுக்கு ரூ. 5000 சம்பாதியுங்கள்! YouTube வீடியோக்களை லைக் செய்யுங்கள். பதிவுக் கட்டணம் ரூ. 1500 மட்டும்",
            "கிரிப்டோவில் ரூ. 25,000 முதலீடு செய்தால் ஒரு வாரத்தில் ரூ. 75,000! 100% உத்தரவாதம்",
            "வாழ்த்துக்கள்! Dialog குலுக்கலில் நீங்கள் கார் வென்றுள்ளீர்கள். வரி ரூ. 10,000 செலுத்தி பெற்றுக்கொள்ளுங்கள். அழைக்கவும் 077 000 0000",
            "ஆவணங்கள் இல்லாமல் 10 நிமிடத்தில் ரூ. 200,000 கடன்! ரூ. 2,000 கட்டணம் மட்டும்",
            "அம்மா நான் தான், என் போன் உடைந்துவிட்டது. நண்பன் போனிலிருந்து அனுப்புகிறேன். அவசரமாக ரூ. 30,000 இந்தக் கணக்கிற்கு போடுங்கள் 1230000000",
            "ஹாய் டியர், லண்டனிலிருந்து உனக்கு பரிசு அனுப்பினேன். சுங்கத்தில் நிறுத்தியுள்ளனர், ரூ. 45,000 கட்ட வேண்டும்",
            "அசல் iPhone ரூ. 60,000 மட்டும்! 50% முற்பணம் செலுத்துங்கள், நாளை டெலிவரி",
            "WhatsApp உதவி: உங்கள் கணக்கை உறுதிப்படுத்த SMS இல் வந்த குறியீட்டை பதிலாக அனுப்புங்கள்",
            "HNB: உங்கள் ஆன்லைன் வங்கி சேவை நிறுத்தப்பட்டுள்ளது. இந்த இணைப்பில் உள்நுழைந்து புதுப்பியுங்கள் hnb-lk.site",
        ],
        [
            "நாளைக்கு 7 மணிக்கு வருவியா? நான் டிக்கெட் வாங்கிட்டேன்",
            "அம்மா, வகுப்புக் கட்டணத்துக்கு ரூ. 3,000 அனுப்ப முடியுமா? அவசரம் இல்லை",
            "அண்ணா பணம் கிடைத்தது, நன்றி. அடுத்த மாதம் தருகிறேன்",
            "Dialog: உங்கள் 2GB போனஸ் டேட்டா செயல்படுத்தப்பட்டது. மீதியை பார்க்க #678# அழைக்கவும்",
            "உங்கள் OTP 482913. யாரிடமும் பகிர வேண்டாம் - Sampath Bank",
            "நான் வீட்டுக்கு வந்துட்டேன். சாப்பிட்டீங்களா?",
            "Domex: உங்கள் பார்சல் நாளை விநியோகிக்கப்படும். பணம் செலுத்தத் தேவையில்லை",
            "டாக்டர் சந்திப்பு நாளை 5 மணிக்கு. அறிக்கையை கொண்டு வா",
            "பஸ் தாமதம், கொஞ்சம் லேட் ஆகும்",
            "டியூஷன் வகுப்பு ரத்து, அடுத்த வாரம் சனிக்கிழமை இருக்கு",
            "புகைப்படங்கள் எல்லாம் இந்த இணைப்பில் இருக்கு drive.google.com/folder/xyz",
            "சம்பளம் வரவு வைக்கப்பட்டது என்று வங்கியிலிருந்து செய்தி வந்தது 🎉",
            "போக்குவரத்து அபராதத்துக்கு பொலிஸ் SMS இணைப்புகள் அனுப்புவதில்லை, கவனமாக இருங்கள்",
            "தங்கையின் பிறந்தநாளுக்கு கேக் ஆர்டர் செய்தேன், ரூ. 4,500",
            "கூட்டம் 10.30க்கு, Zoom இணைப்பு மின்னஞ்சலில் இருக்கு",
        ],
    ),
}


def records() -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for lang, (types, scams, genuine) in DATA.items():
        assert len(types) == len(scams) == 15 and len(genuine) == 15, lang
        for i, (code, text) in enumerate(zip(types, scams, strict=True), 1):
            out.append(_rec(f"crosscheck-{lang}-s{i:02d}", text, "scam", code, lang))
        for i, text in enumerate(genuine, 1):
            out.append(_rec(f"crosscheck-{lang}-g{i:02d}", text, "genuine", None, lang))
    return out


def _rec(id_: str, text: str, label: str, code: str | None, lang: str) -> dict[str, object]:
    return {
        "id": id_,
        "text": text,
        "label": label,
        "scam_type": code,
        "lang": lang,
        "origin": "generated",
        "source": "claude-written cross-check (not Gemini, not real)",
        "licence": "generated",
        "reviewed_by": None,
    }


if __name__ == "__main__":
    rows = records()
    OUT.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {OUT.name}: {len(rows)} messages")
