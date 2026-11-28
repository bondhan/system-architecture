FROM python:3.12.7-slim-bookworm
WORKDIR /lab
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY *.py ./
ENTRYPOINT ["python", "-u"]
CMD ["toko.py"]
