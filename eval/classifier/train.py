"""Train the phone scam classifier with TensorFlow / Keras (spec 006 T017; research R1).

    uv run --project backend --with tensorflow python eval/classifier/train.py   (repo root)

The same steps run in Google Colab: eval/classifier/train_colab.ipynb.

Logistic regression = one Dense(1, sigmoid) layer over the hashed character n-grams of
features.py, with class weights so scams and genuine messages count equally. Writes
eval/classifier/out/model.npz (weights, bias, version) and samples.json (texts for the app's
parity test). TensorFlow is only needed here: the server and the app never install it.

While there are no real scoring messages yet, 20% of the training messages are held out as a
*practice* set so the pipeline can be tried end to end; score.py labels that score as practice.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from eval.classifier.features import BUCKETS, vectorise
from eval.classifier.split import OUT as SPLIT_OUT
from eval.classifier.split import is_test, load_messages, split

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "classifier" / "out"
EPOCHS = 30
BATCH = 32
L2 = 1e-5
LEARNING_RATE = 0.01
PRACTICE_PCT = 20
EXTRA_SAMPLES = [
    "See you at 7 for dinner",
    "Your OTP is 482913. Do not share it with anyone.",
    "Please send me the 6-digit code you just got to join the Zoom meeting",
    "ok",
    "ඔබගේ BOC ගිණුම අත්හිටුවා ඇත. වහාම තහවුරු කරන්න",
    "உங்கள் கணக்கு முடக்கப்பட்டுள்ளது, உடனே இந்த இணைப்பை அழுத்தவும்",
    "Machan oyata awa code eka mata ewanna",
    "😀 emoji and 𝐛𝐨𝐥𝐝 letters outside the basic plane",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--include-unreviewed",
        action="store_true",
        help="practice runs only: also train on Sinhala/Tamil generated messages not yet reviewed",
    )
    args = ap.parse_args()

    import tensorflow as tf  # only here: the rest of the pipeline does not need TensorFlow
    from tensorflow import keras

    messages = load_messages()
    if not messages:
        print("No messages yet in eval/messages/.")
        return 1
    result = split(messages, include_unreviewed=args.include_unreviewed)
    SPLIT_OUT.write_text(json.dumps(result.__dict__, indent=2) + "\n", encoding="utf-8")

    by_id = {m["id"]: m for m in messages}
    train_ids = result.train
    practice_ids: list[str] = []
    if not result.test:
        practice_ids = [i for i in train_ids if is_test("practice-" + i, PRACTICE_PCT)]
        train_ids = [i for i in train_ids if i not in set(practice_ids)]
        print(f"No real scoring messages yet: holding out {len(practice_ids)} as a practice set.")

    rows = [vectorise(by_id[i]["text"]) for i in train_ids]
    y = np.array([1.0 if by_id[i]["label"] == "scam" else 0.0 for i in train_ids], np.float32)
    indices = [[r, b] for r, v in enumerate(rows) for b in v]
    values = [x for v in rows for x in v.values()]
    x = tf.sparse.reorder(
        tf.SparseTensor(indices=indices, values=values, dense_shape=[len(rows), BUCKETS])
    )
    pos = float(y.sum())
    neg = float(len(y) - pos)
    if not pos or not neg:
        print("Training needs both scam and genuine messages.")
        return 1
    class_weight = {0: len(y) / (2 * neg), 1: len(y) / (2 * pos)}

    keras.utils.set_random_seed(7)
    model = keras.Sequential(
        [
            keras.Input(shape=(BUCKETS,), sparse=True),
            keras.layers.Dense(
                1, activation="sigmoid", kernel_regularizer=keras.regularizers.l2(L2)
            ),
        ]
    )
    model.compile(optimizer=keras.optimizers.Adam(LEARNING_RATE), loss="binary_crossentropy")
    data = tf.data.Dataset.from_tensor_slices((x, y)).shuffle(len(y), seed=7).batch(BATCH)
    model.fit(data, epochs=EPOCHS, class_weight=class_weight, verbose=0)

    kernel, bias = model.layers[0].get_weights()
    digest = hashlib.sha256("\n".join(sorted(train_ids)).encode()).hexdigest()[:6]
    version = f"{date.today().isoformat()}-{digest}"
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "train_info.json").write_text(
        json.dumps({"include_unreviewed": args.include_unreviewed}) + "\n", encoding="utf-8"
    )
    np.savez(
        OUT_DIR / "model.npz",
        kernel=kernel[:, 0].astype(np.float32),
        bias=np.float32(bias[0]),
        version=version,
    )
    (OUT_DIR / "practice_ids.json").write_text(json.dumps(practice_ids) + "\n", encoding="utf-8")

    # Parity samples for the app: a spread of training messages plus awkward strings.
    picked = [by_id[i]["text"] for i in sorted(train_ids)[:: max(1, len(train_ids) // 32)]]
    (OUT_DIR / "samples.json").write_text(
        json.dumps(picked[:32] + EXTRA_SAMPLES, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"trained {version} on {len(y)} messages ({int(pos)} scam, {int(neg)} genuine)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
