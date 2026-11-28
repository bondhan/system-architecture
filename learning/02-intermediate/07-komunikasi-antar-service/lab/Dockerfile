FROM python:3.12.7-slim-bookworm
WORKDIR /lab
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY *.proto ./
# Hasilkan kode klien/server dari kontrak .proto saat build
RUN python -m grpc_tools.protoc -I. --python_out=. --grpc_python_out=. pesanan.proto pesanan_v1.proto
COPY *.py ./
ENTRYPOINT ["python", "-u"]
CMD ["server.py"]
