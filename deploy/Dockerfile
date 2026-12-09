FROM python:3.12-slim
WORKDIR /srv/ageessay
RUN useradd --uid 10001 --create-home ageessay
COPY source/server.py ./server.py
USER ageessay
ENV AG_BIND=0.0.0.0 AG_PORT=8765 PYTHONUNBUFFERED=1
EXPOSE 8765
CMD ["python", "server.py"]
