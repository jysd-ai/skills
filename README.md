# Skills Catalog

## Available

- `doc2x-ocr-markdown`
  - Convert PDF or image files to Markdown with Doc2X OCR and extract embedded images to local files
  - Env: `DOC2X_APIKEY`
  - Workflow:
    1. Validate `DOC2X_APIKEY`
    2. Run `scripts/doc2x_ocr.py`
    3. Returns output folder and generated Markdown path
  - Quick Start:
    ```bash
    export DOC2X_APIKEY='sk-...'
    python scripts/doc2x_ocr.py pdf ./input.pdf --outdir ./output
    ```

- `concept-dissector-9step`
  - Deep concept learning via strict 9-step workflow (Overview, Definition, Deconstruct, Mechanism, Ecology, Comparison, Practice, Critique, Synthesis)
  - Use when: users ask to understand, teach, benchmark, or critically evaluate a concept
  - 9-Step Framework:
    1. 整体观照 (Macro Overview)
    2. 本质界定 (Essence & Boundaries) - includes "What it is NOT"
    3. 结构拆解 (Structural Anatomy)
    4. 原理探微 (Underlying Mechanism)
    5. 生态位评估 (Ecological Niche)
    6. 横向比较 (Horizontal Benchmarking) - Markdown comparison table
    7. 实践操刀 (Minimal Practice) - MRE + Friction Point
    8. 批判评估 (Critical Critique) - failure boundaries
    9. 合成内化 (Intuitive Synthesis) - everyday analogy