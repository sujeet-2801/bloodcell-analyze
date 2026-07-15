import os
import shutil
import random

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp")

def is_image(f):
    return f.lower().endswith(IMAGE_EXTS)

def split_data(source):
    train_dir = os.path.join(source, "train")
    val_dir   = os.path.join(source, "val")
    test_dir  = os.path.join(source, "test")

    # delete old split
    for d in [train_dir, val_dir, test_dir]:
        if os.path.exists(d):
            shutil.rmtree(d)

    # find class folders
    classes = [
        c for c in os.listdir(source)
        if os.path.isdir(os.path.join(source, c))
        and c not in ("train", "val", "test")
    ]

    for cls in classes:
        cls_path = os.path.join(source, cls)

        images = [f for f in os.listdir(cls_path) if is_image(f)]
        random.shuffle(images)

        total = len(images)
        n_train = int(total * 0.7)
        n_val = int(total * 0.2)

        train_imgs = images[:n_train]
        val_imgs   = images[n_train:n_train + n_val]
        test_imgs  = images[n_train + n_val:]

        for folder, img_list in [
            (train_dir, train_imgs),
            (val_dir, val_imgs),
            (test_dir, test_imgs),
        ]:
            dest = os.path.join(folder, cls)
            os.makedirs(dest, exist_ok=True)
            for img in img_list:
                shutil.copy2(os.path.join(cls_path, img), os.path.join(dest, img))

        print(f"{cls}: total={total}, train={len(train_imgs)}, val={len(val_imgs)}, test={len(test_imgs)}")

    print("\nSplit complete! You now have train/val/test folders.")

# RUN
split_data("dataset")
