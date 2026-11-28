import os
import cv2
import numpy as np
from pathlib import Path

def segment_all_characters():
    src_path = Path("assets/Gemini_Generated_Image_l3uwy6l3uwy6l3uw.jpg")
    out_dir = Path("assets/characters")
    out_dir.mkdir(parents=True, exist_ok=True)

    if not src_path.exists():
        print(f"Error: {src_path} not found!")
        return

    img = cv2.imread(str(src_path))
    h, w, _ = img.shape
    print(f"Loaded source image: {w}x{h}")

    cw = w // 5
    rh = h // 2

    char_meta = [
        ("char_01_orange_bow.png", "#F97316", "اوني كورن"),
        ("char_02_cyan_hat.png", "#06B6D4", "الساحر السماوي الأنيق"),
        ("char_03_crystal_dome.png", "#E2E8F0", "القبة البلورية الهندسية"),
        ("char_04_red_propeller.png", "#EF4444", "الجيلي الأحمر بمروحة"),
        ("char_05_dark_monocle.png", "#B45309", "المحقق الداكن بعدسة"),
        ("char_06_blue_beret.png", "#3B82F6", "الفنان الأزرق ببيريه"),
        ("char_07_green_frog.png", "#10B981", "ضفدع الجيلي الأخضر"),
        ("char_08_yellow_glasses.png", "#EAB308", "المفكر الذهبي بنظارات"),
        ("char_09_pink_heart.png", "#EC4899", "القلب الزهري بنظارات"),
        ("char_10_purple_droplet.png", "#8B5CF6", "قطرة التفكير البنفسجية"),
    ]

    idx = 0
    for r in range(2):
        for c in range(5):
            fname, theme_color, title = char_meta[idx]
            x1 = c * cw
            x2 = (c + 1) * cw
            y1 = r * rh
            y2 = (r + 1) * rh
            cell = img[y1:y2, x1:x2].copy()
            ch_h, ch_w, _ = cell.shape

            # 1. Convert to grayscale and LAB for robust background separation
            gray = cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY)
            
            # 2. Outer border flood-fill to find connected background
            # The background is connected to the cell boundaries.
            # We create an oversized mask for cv2.floodFill (h+2, w+2)
            flood_mask = np.zeros((ch_h + 2, ch_w + 2), dtype=np.uint8)
            
            # Sample border background intensity (typically 0 - 30)
            border_samples = np.concatenate([
                gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]
            ])
            bg_val = float(np.median(border_samples))
            tolerance = max(18, int(bg_val + 16))

            # Flood fill from all 4 borders
            flood_img = cell.copy()
            diff = (tolerance, tolerance, tolerance)
            
            # Seed points along outer border
            seeds = []
            for sx in range(0, ch_w, 20):
                seeds.append((sx, 0))
                seeds.append((sx, ch_h - 1))
            for sy in range(0, ch_h, 20):
                seeds.append((0, sy))
                seeds.append((ch_w - 1, sy))

            for sx, sy in seeds:
                if flood_mask[sy + 1, sx + 1] == 0:
                    pixel_val = gray[sy, sx]
                    if pixel_val <= tolerance + 15:
                        cv2.floodFill(
                            flood_img,
                            flood_mask,
                            (sx, sy),
                            (0, 0, 0),
                            diff,
                            diff,
                            flags=cv2.FLOODFILL_MASK_ONLY | (255 << 8)
                        )

            # flood_mask pixels with 255 are background!
            bg_mask = flood_mask[1:-1, 1:-1] == 255

            # Refine foreground mask (invert background)
            fg_mask = (~bg_mask).astype(np.uint8) * 255

            # Morphological closing to fill small gaps inside character
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
            fg_mask = cv2.morphologyEx(fg_mask, cv2.MORPH_CLOSE, kernel)

            # Find the largest connected component (the main character body)
            num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(fg_mask)
            if num_labels > 1:
                # Label 0 is background, find largest foreground component
                largest_label = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
                main_char_mask = (labels == largest_label).astype(np.uint8) * 255
                
                # Also include any secondary parts with significant area (> 2% of largest)
                max_area = stats[largest_label, cv2.CC_STAT_AREA]
                for l_idx in range(1, num_labels):
                    if stats[l_idx, cv2.CC_STAT_AREA] > max_area * 0.02:
                        main_char_mask = np.maximum(main_char_mask, (labels == l_idx).astype(np.uint8) * 255)
                        
                fg_mask = main_char_mask

            # Fill any enclosed holes (e.g. eyes, dark inner refractions)
            # Find contours and fill external
            contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            clean_mask = np.zeros_like(fg_mask)
            cv2.drawContours(clean_mask, contours, -1, 255, thickness=cv2.FILLED)

            # Smooth the boundary edges with subtle anti-aliasing
            blurred = cv2.GaussianBlur(clean_mask.astype(np.float32), (5, 5), 1.2)
            alpha = np.clip(blurred, 0, 255).astype(np.uint8)

            # Ensure pure zero alpha on the outer boundary
            alpha[clean_mask == 0] = 0

            # Crop tightly to character bounds with 8px margin
            coords = np.argwhere(clean_mask > 0)
            if len(coords) > 0:
                ymin, xmin = coords.min(axis=0)
                ymax, xmax = coords.max(axis=0)
                margin = 8
                ymin = max(0, ymin - margin)
                xmin = max(0, xmin - margin)
                ymax = min(ch_h, ymax + margin)
                xmax = min(ch_w, xmax + margin)

                cropped_cell = cell[ymin:ymax, xmin:xmax]
                cropped_alpha = alpha[ymin:ymax, xmin:xmax]
            else:
                cropped_cell = cell
                cropped_alpha = alpha

            # Merge B, G, R with the clean Alpha channel
            b, g, r_ch = cv2.split(cropped_cell)
            rgba = cv2.merge([b, g, r_ch, cropped_alpha])

            # Save clean transparent PNG
            out_file = out_dir / fname
            cv2.imwrite(str(out_file), rgba)
            print(f"Extracted clean organic sprite [{idx+1}/10]: {fname} ({cropped_cell.shape[1]}x{cropped_cell.shape[0]})")
            idx += 1

    print("All 10 organic character sprites successfully segmented with 100% transparent background!")

if __name__ == "__main__":
    segment_all_characters()

