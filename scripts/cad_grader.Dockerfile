# Shared FreeCAD 1.1 + validator image for scripts/cad_env.py: cad-bench tests/Dockerfile minus its
# task-specific COPY lines (references, tests and license notices are mounted per run instead).
#   docker build -t cad-grader -f scripts/cad_grader.Dockerfile scripts
# with the held-back reference.FCStd baked at /opt/grader and the scorer/driver
FROM condaforge/miniforge3@sha256:7de9956cd783d48955835e61b8d212c26b2df901d5a5be8217bd58fb6c1bd5a4

# `ocp` is the OCCT binding the validator's v2 geometry scorer imports. It comes
# from conda rather than the validator's `v2` extra so that OCP and FreeCAD link
# against the same VTK: the pip wheel pins vtk==9.6.2, pip cannot uninstall the
# conda-owned vtk to reach it, and conda cannot place vtk 9.6.2 beside
# freecad 1.1.0 on python 3.12 (libboost conflict). OCP loads
# libvtkWrappingPythonCore at import, so the two must agree.
RUN mamba install -n base -y -c conda-forge \
        python=3.12 "freecad=1.1.0" "numpy=2.4.6" "ocp=7.9.3.1" scipy pydantic \
 && mamba clean -afy

RUN echo /opt/conda/lib > "$(python -c 'import site; print(site.getsitepackages()[0])')/freecad.pth" \
 && python -c "import FreeCAD, numpy, pydantic, scipy; assert FreeCAD.Version()[:3] == ['1', '1', '0'], FreeCAD.Version(); assert numpy.__version__ == '2.4.6', numpy.__version__; print('runtime ok: FreeCAD', '.'.join(FreeCAD.Version()[:3]), 'numpy', numpy.__version__)" \
 && freecadcmd --version \
 && ! command -v ccx

RUN userdel -r ubuntu 2>/dev/null || true

WORKDIR /app

ENV FREECAD_LIB=/opt/conda/lib:/opt/conda/Mod:/opt/conda/share/Mod

# Installed without the `v2` extra: conda already supplies OCP above, and the
# extra would pull the pip wheel and its conflicting vtk pin. The import check
# is what proves the v2 backend actually loads in this image.
ARG FREECAD_VALIDATOR_VERSION=0.6.0
RUN python -m pip install --no-cache-dir \
        "gnucleus-freecad-validator==${FREECAD_VALIDATOR_VERSION}" \
 && python -c "from importlib.metadata import version; import FreeCAD, freecad_validator; from OCP.BRepBndLib import BRepBndLib; from freecad_validator import Validator; validator_version = version('gnucleus-freecad-validator'); assert FreeCAD.Version()[:3] == ['1', '1', '0'], FreeCAD.Version(); assert validator_version == '${FREECAD_VALIDATOR_VERSION}', validator_version; assert callable(BRepBndLib.AddOBB_s); Validator(scorer_version='v2'); print('verifier runtime ok:', FreeCAD.Version()[:3], validator_version, 'v2 scorer ok')"

