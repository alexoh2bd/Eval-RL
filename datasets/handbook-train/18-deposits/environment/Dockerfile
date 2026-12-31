# HANDBOOK v1.1 task image: self-contained, built per task (no shared base image).
# The mock services are built from environment/base/; the task layers follow the marker below.
FROM python:3.13-slim

ARG GIT_SHA=3a195d59d
ENV WORKDIR=/workdir

RUN groupadd -g 1000 model && \
    useradd -m -u 1000 -g 1000 model && \
    gpasswd -d model root || true

RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        awscli sudo curl zip unzip poppler-utils imagemagick && \
    apt-get clean

RUN pip install --no-cache-dir \
        uv==0.11.8 \
        pdf2image==1.16.3 \
        pandas==2.2.3 \
        numpy==2.4.3

WORKDIR /app

# Deps layer: copy only manifests/lockfiles so `uv sync` stays cached when
# source changes.
COPY base/pyproject.toml base/uv.lock /app/
COPY base/packages/core/pyproject.toml            /app/packages/core/
COPY base/packages/google_calendar/pyproject.toml /app/packages/google_calendar/
COPY base/packages/google_mail/pyproject.toml     /app/packages/google_mail/
COPY base/packages/jira/pyproject.toml            /app/packages/jira/
COPY base/packages/mcp_proxy/pyproject.toml       /app/packages/mcp_proxy/
COPY base/packages/read_file_safe/pyproject.toml  /app/packages/read_file_safe/
COPY base/packages/shopify/pyproject.toml         /app/packages/shopify/
COPY base/packages/slack/pyproject.toml           /app/packages/slack/
COPY base/packages/handbook/pyproject.toml         /app/packages/handbook/

RUN \
    uv sync --frozen --no-install-workspace --all-extras

# Source layer.
COPY base/ /app

# Finalize workspace package install. External deps were cached above, so this
# step only links editable workspace packages and is fast.
RUN \
    uv sync --frozen --all-packages --all-extras


# Verifier deps: tests/test.sh pip-installs these at runtime; baking them in
# makes the verifier fast and network-independent.
RUN pip install --no-cache-dir openpyxl pdfplumber python-docx
RUN mkdir -p ${WORKDIR} && chown -R model:model ${WORKDIR}

# Lock down sibling MCP-server source from the model user (uid 1000). handbook
# is the only server that runs as model; the rest run as root and never need
# to be readable by the agent. handbook eagerly imports its full dependency
# tree (incl. read_file_safe) before drop_privileges, so nothing else under
# /app/packages needs to stay readable post-setuid. /app/packages itself stays
# traversable so agents get a clean Permission denied rather than "directory
# doesn't exist".
RUN find /app/packages -mindepth 1 -maxdepth 1 -type d ! -name handbook \
        -exec chown -R root:root {} + -exec chmod -R go-rwx {} +

RUN echo "$GIT_SHA" > /app/.git-sha

WORKDIR /workdir

# ---- task layers ----
USER root

# Document and spreadsheet tools, installed into the system Python, so they supersede
# the pandas/numpy/pdf2image/openpyxl/pdfplumber/python-docx versions above. The agent
# reaches them only through the handbook MCP server's executeBash/executePython, which
# run as `model`; the grader uses the same tools.
RUN apt-get update && apt-get install -y --no-install-recommends \
    poppler-utils \
    file \
    jq \
    unzip \
    tesseract-ocr \
    tesseract-ocr-eng \
    tesseract-ocr-osd \
    tesseract-ocr-script-latn \
    ghostscript \
    qpdf \
    imagemagick \
    libreoffice \
    fonts-liberation \
    libgl1 \
    libglx-mesa0 \
    libglvnd0 \
    && rm -rf /var/lib/apt/lists/* \
    && fc-cache -f

RUN pip install --no-cache-dir \
    pandas==3.0.3 numpy==2.4.4 scipy==1.17.1 openpyxl==3.1.5 xlsxwriter==3.2.9 python-calamine==0.8.2 formulas[excel]==1.3.4 python-pptx==1.0.2 python-docx==1.2.0 lxml==6.1.0 pdfplumber==0.11.9 PyMuPDF==1.27.2.3 PyPDF2==3.0.1 pypdf==6.11.0 pdfminer.six==20251230 pdf2image==1.17.0 Pillow==12.2.0 matplotlib==3.10.9 seaborn==0.13.2 pikepdf==10.10.0 pypdfium2==5.12.1 reportlab==5.0.0 fpdf2==2.8.7 pdfrw==0.4 pytesseract==0.3.13 ocrmypdf==17.7.0 docx2txt==0.9 mammoth==1.12.0 xlrd==2.0.2 Wand==0.7.2 opencv-python-headless==5.0.0.93 imageio==2.37.4 onnxruntime==1.27.0 pyclipper==1.4.0 shapely==2.1.2 PyYAML==6.0.3 six==1.17.0 tqdm==4.69.0

# --no-deps so rapidocr uses the already-installed opencv-python-headless
# instead of pulling in the GUI opencv-python alongside it. The pinned wheel is
# pure Python but declares Python <3.13, and the mock services need 3.13.
RUN pip install --no-cache-dir --no-deps --ignore-requires-python rapidocr-onnxruntime==1.4.4

# Fail the build if any document-processing module can't be imported.
RUN python -c "import importlib; \
    [importlib.import_module(m) for m in [ \
        'pandas', 'numpy', 'scipy', 'openpyxl', 'xlsxwriter', 'python_calamine', 'formulas', 'pptx', 'docx', 'lxml', \
        'pdfplumber', 'fitz', 'PyPDF2', 'pypdf', 'pdfminer', 'pdf2image', \
        'pikepdf', 'pypdfium2', 'reportlab', 'fpdf', 'pdfrw', \
        'pytesseract', 'ocrmypdf', 'rapidocr_onnxruntime', \
        'docx2txt', 'mammoth', 'xlrd', 'wand', 'cv2', 'imageio', \
        'PIL', 'matplotlib', 'seaborn']]"

# Autograder CLI. harbor-rewardkit is installed by tests/test.sh at grading time.
RUN apt-get update && apt-get install -y --no-install-recommends nodejs npm ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g opencode-ai@1.18.31

# Seeded state, twice: the live copies the agent works on, and root-only snapshots the grader compares against.
COPY initial_external_services/ /data/
COPY initial_external_services/ /initial_data/
COPY initial_workspace/ /workdir/
COPY initial_workspace/ /initial_workspace/

RUN chown -R root:root /initial_workspace /initial_data /data \
    && chmod 700 /initial_workspace /initial_data /data \
    && chown -R model:model /workdir

# HANDBOOK_TOOL_SETS selects the mock services' tool sets; the harness passes it to the launcher.
ENV INPUTDIR=/data OUTPUTDIR=/data HANDBOOK_TOOL_SETS="handbook_ds_all google_mail_contacts slack_core google_mail_core google_calendar_core jira_core shopify_core"
ENV OH_MCP_URL=http://localhost:8000/mcp OH_RUNNER_USER=model
