"""
Train a category classifier on for_training/final_train.csv.

Predicts one of the eight main categories. It does not predict subcategory.
Inventory images in this split are for local experiments and are not cleared
for redistribution.

Example:
    python scripts/train_category_baseline.py --epochs 8
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import pandas as pd
import torch
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
MODEL_DIR = OUTPUT_DIR / "models"


class CraftDataset(Dataset):
    def __init__(self, frame: pd.DataFrame, label_to_index: dict[str, int], train: bool):
        self.frame = frame.reset_index(drop=True)
        self.label_to_index = label_to_index
        if train:
            self.transform = transforms.Compose([
                transforms.Resize(256),
                transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
                transforms.RandomHorizontalFlip(),
                transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.1),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
        else:
            self.transform = transforms.Compose([
                transforms.Resize(256),
                transforms.CenterCrop(224),
                transforms.ToTensor(),
                transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])

    def __len__(self) -> int:
        return len(self.frame)

    def __getitem__(self, index: int):
        row = self.frame.iloc[index]
        path = OUTPUT_DIR / str(row.image_path)
        with Image.open(path) as image:
            tensor = self.transform(image.convert("RGB"))
        label = self.label_to_index[row.category]
        return tensor, label


def set_seed(seed: int) -> None:
    random.seed(seed)
    torch.manual_seed(seed)


def run_epoch(model, loader, criterion, optimizer, device) -> tuple[float, float]:
    training = optimizer is not None
    model.train(training)
    total_loss = 0.0
    correct = 0
    seen = 0
    for images, labels in loader:
        images = images.to(device)
        labels = labels.to(device)
        with torch.set_grad_enabled(training):
            logits = model(images)
            loss = criterion(logits, labels)
            if training:
                optimizer.zero_grad()
                loss.backward()
                optimizer.step()
        total_loss += float(loss.item()) * len(labels)
        correct += int((logits.argmax(dim=1) == labels).sum().item())
        seen += len(labels)
    return total_loss / max(seen, 1), correct / max(seen, 1)


def predict(model, loader, device) -> tuple[list[int], list[int]]:
    model.eval()
    truth, guessed = [], []
    with torch.no_grad():
        for images, labels in loader:
            logits = model(images.to(device))
            guessed.extend(logits.argmax(dim=1).cpu().tolist())
            truth.extend(labels.tolist())
    return truth, guessed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=8)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    set_seed(args.seed)

    label_to_index = json.loads((OUTPUT_DIR / "processed" / "category_labels.json").read_text(encoding="utf-8"))
    index_to_label = {int(index): label for label, index in label_to_index.items()}
    names = [index_to_label[index] for index in range(len(index_to_label))]
    splits = {
        name: pd.read_csv(OUTPUT_DIR / "for_training" / f"final_{name}.csv")
        for name in ("train", "val", "test")
    }
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    loaders = {
        name: DataLoader(
            CraftDataset(frame, label_to_index, train=(name == "train")),
            batch_size=args.batch_size,
            shuffle=(name == "train"),
            num_workers=0,
        )
        for name, frame in splits.items()
    }
    weights = models.ResNet18_Weights.DEFAULT
    model = models.resnet18(weights=weights)
    model.fc = nn.Linear(model.fc.in_features, len(names))
    model = model.to(device)
    counts = splits["train"].category.value_counts()
    class_weight = torch.tensor(
        [len(splits["train"]) / (len(names) * int(counts.get(name, 1))) for name in names],
        dtype=torch.float32,
        device=device,
    )
    criterion = nn.CrossEntropyLoss(weight=class_weight)
    optimizer = torch.optim.Adam(model.parameters(), lr=args.lr)
    history = []
    best_val = -1.0
    best_state = None
    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = run_epoch(model, loaders["train"], criterion, optimizer, device)
        val_loss, val_acc = run_epoch(model, loaders["val"], criterion, None, device)
        history.append({
            "epoch": epoch,
            "train_loss": round(train_loss, 4),
            "train_accuracy": round(train_acc, 4),
            "val_loss": round(val_loss, 4),
            "val_accuracy": round(val_acc, 4),
        })
        print(f"epoch {epoch}: train_acc={train_acc:.3f} val_acc={val_acc:.3f}")
        if val_acc > best_val:
            best_val = val_acc
            best_state = {key: value.detach().cpu().clone() for key, value in model.state_dict().items()}
    if best_state is not None:
        model.load_state_dict(best_state)
    truth, guessed = predict(model, loaders["test"], device)
    report = classification_report(
        truth, guessed, labels=list(range(len(names))), target_names=names, output_dict=True, zero_division=0
    )
    matrix = confusion_matrix(truth, guessed, labels=list(range(len(names)))).tolist()
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    torch.save({"state_dict": model.state_dict(), "labels": names}, MODEL_DIR / "category_resnet18.pt")
    result = {
        "task": "main_category_only",
        "epochs": args.epochs,
        "best_val_accuracy": round(best_val, 4),
        "test_accuracy": report["accuracy"],
        "test_macro_f1": report["macro avg"]["f1-score"],
        "history": history,
        "classification_report": report,
        "confusion_matrix_labels": names,
        "confusion_matrix": matrix,
        "train_images": len(splits["train"]),
        "val_images": len(splits["val"]),
        "test_images": len(splits["test"]),
        "note": "Local experiment. Inventory images are not cleared for redistribution. Subcategory was not trained.",
    }
    out = OUTPUT_DIR / "reports" / "training_baseline.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"test_accuracy={report['accuracy']:.3f} macro_f1={report['macro avg']['f1-score']:.3f}")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
