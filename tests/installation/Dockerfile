# CI-only Python runtime. Use a wheelhouse containing the built wheel and its locked dependencies.
FROM python:3.12-slim-trixie@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN --mount=type=bind,source=wheels,target=/wheels,readonly \
    python -m pip install --no-cache-dir --no-index --find-links=/wheels /wheels/maple_oss-*.whl \
    && python -m pip check
COPY --chmod=0444 smoke.py /opt/smoke.py
COPY --chmod=0444 connect_qualification.py _connect_probe.py _enterprise_delivery.py /opt/tools/
USER 65532:65532
ENTRYPOINT ["python", "-I", "-B", "/opt/smoke.py"]
