# Creating Custom Patterns for Your Oasis

You can design your own patterns for your Oasis device in two ways: **algorithmic
patterns** generated from math, or **freehand patterns** you draw by hand. Both are
created and uploaded through the Grounded pattern flow, then sent to the table from
the mobile app.

---

## 1. Algorithmic patterns (Sandify → `.thr`)

Use [Sandify](http://sandify.org/) to generate math-based designs and export them as
a Theta Rho (`.thr`) file.

**Basic setup in Sandify:**

1. Go to [sandify.org](http://sandify.org/).
2. Under **Machines**, set **Type** to **Polar**.
3. Set **Max Radius** to **100**.
4. Build your design in **Layers**.
5. When finished, choose **File → Export As → Theta Rho**.

Then upload the `.thr` file at <https://app.grounded.so> under **My Patterns**.

---

## 2. Freehand patterns (Inkscape → SVG)

You can also draw your own continuous path as an SVG using vector software like
[Inkscape](https://inkscape.org/).

**Basic flow:**

1. Log in at <https://app.grounded.so>.
2. Download the **SVG template** from the left sidebar.
3. Open it in Inkscape.
4. Draw a **single continuous path** with the **Pen** tool.
5. Save the final file as **SVG**.
6. Go back to <https://app.grounded.so> → **My Patterns**.
7. Click **Add New**, name the pattern, and upload the SVG.

> **Tracing an image:** Import a JPG or PNG into Inkscape as a reference, lower its
> opacity, lock that layer, and trace over it with the Pen tool.

---

## Sending a pattern to the table (mobile app)

1. Open the Oasis app and connect to your device.
2. Run **Spiral In to Out** or **Out to In** to clear the sand.
3. Scroll to the bottom of the queue and tap **Add Track**.
4. Open the **My Tracks** tab and add your pattern to the queue.

---

## Important details

- **Freehand files must be a single unbroken path.** The table needs one continuous
  path to draw the pattern correctly.
- **Custom patterns go through Grounded first.** Even if Home Assistant is already
  controlling your table, custom patterns still need to be created and uploaded
  through the Grounded pattern flow before they can be used.

---

## Quick reference

| Method      | Tool     | Export format | Upload location             |
| ----------- | -------- | ------------- | --------------------------- |
| Algorithmic | Sandify  | `.thr`        | app.grounded.so → My Patterns |
| Freehand    | Inkscape | `.svg`        | app.grounded.so → My Patterns |
