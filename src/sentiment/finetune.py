"""Fine-tune a private copy of MiniLM on training labels only."""
import os
from collections import Counter
from src.sentiment.train import load, validated, ROOT, LABELS

BASE = "sentence-transformers/all-MiniLM-L6-v2"
DEST = ROOT / "minilm-aspect"


def encode(tokenizer, rows):
    return tokenizer([r["aspect"] for r in rows], [r["sentence"] for r in rows],
                     padding="max_length",truncation=True,max_length=64,return_tensors="pt")


def run():
    os.environ.setdefault("HF_HOME", str(ROOT.parent.absolute() / "hf"))
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification, set_seed
    set_seed(37)
    rows = load("silver.jsonl")
    validated(load("sample.jsonl"),rows)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    tokenizer = AutoTokenizer.from_pretrained(BASE,local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE,local_files_only=True,num_labels=len(LABELS),id2label=dict(enumerate(LABELS)),
        label2id={name:i for i,name in enumerate(LABELS)}).to(device)
    tokens = encode(tokenizer,rows)
    y = torch.tensor([LABELS.index(r["label"]) for r in rows])
    weights = torch.bincount(y,minlength=len(LABELS)).float().clamp_min(1).rsqrt().to(device)
    loss_fn = torch.nn.CrossEntropyLoss(weight=weights)
    optimizer = torch.optim.AdamW(model.parameters(),lr=4e-5,weight_decay=.01)
    print(device,Counter(r["label"] for r in rows),flush=True)
    model.train()
    for epoch in range(4):
        losses = []
        for ids in torch.randperm(len(rows)).split(32):
            optimizer.zero_grad(set_to_none=True)
            logits = model(**{k:v[ids].to(device) for k,v in tokens.items()}).logits
            loss = loss_fn(logits,y[ids].to(device))
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
            optimizer.step()
            losses.append(loss.item())
        print("epoch",epoch+1,"loss",sum(losses)/len(losses),flush=True)
    model.cpu().save_pretrained(DEST)
    tokenizer.save_pretrained(DEST)


if __name__ == "__main__":
    run()
