# Build context is prepared by scripts/build_qa_image.py, never the full workspace.
FROM python:3.12-slim
RUN pip install --no-cache-dir pytest==8.4.1 pyyaml==6.0.2
COPY tests /opt/suite/tests
COPY run_suite.py /opt/suite/run_suite.py
RUN chmod -R a+rX /opt/suite
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/submission
USER 65534:65534
ENTRYPOINT ["python", "/opt/suite/run_suite.py"]
