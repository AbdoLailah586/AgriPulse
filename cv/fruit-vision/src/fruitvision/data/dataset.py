import torch
from torch.utils.data import Dataset
from torchvision.transforms import v2

from ..preprocessing.image import PreprocessSpec, load_image, to_array
from .manifest import Record

# Augmentation runs on the PIL image, train split only. Hue is left alone: colour IS ripeness.
AUGMENT = v2.Compose([
    v2.RandomHorizontalFlip(),
    v2.RandomRotation(15),
    v2.RandomResizedCrop(256, scale=(0.8, 1.0), antialias=True),
    v2.ColorJitter(brightness=0.2, contrast=0.2),
])


class ImageDataset(Dataset):
    def __init__(self, records: list[Record], spec: PreprocessSpec, augment: bool = False):
        self.records, self.spec, self.augment = records, spec, augment

    def __len__(self) -> int:
        return len(self.records)

    def __getitem__(self, i: int) -> tuple[torch.Tensor, torch.Tensor]:
        record = self.records[i]
        img = load_image(record.path)
        if self.augment:
            img = AUGMENT(img)
        x = torch.from_numpy(to_array(img, self.spec).copy())
        return x, torch.tensor(record.label, dtype=torch.float32)
