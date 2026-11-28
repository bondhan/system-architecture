# Pemetaan Alat Lab → Layanan Cloud

> Untuk BL-10. Lab memakai alat open source di Docker; tabel ini membantu pembaca menemukan padanannya di cloud.
> Tumbuh seiring bab ditulis. **Nama layanan cloud sering berubah**: verifikasi ke dokumentasi resmi saat menulis bab, lalu isi kolom "Terakhir dicek".
> Tabel ini hanya memetakan peran, bukan merekomendasikan vendor.

| Peran | Alat di lab | AWS | GCP | Azure | Bab | Terakhir dicek |
|---|---|---|---|---|---|---|
| Database relasional terkelola | PostgreSQL | RDS / Aurora | Cloud SQL | Azure Database for PostgreSQL | B05, I01 | |
| Cache in-memory | Redis | ElastiCache | Memorystore | Azure Cache for Redis | B07 | |
| Object storage | SeaweedFS (S3 API) | S3 | Cloud Storage | Blob Storage | I10 | |
| Antrean pesan | RabbitMQ / Redis Streams | SQS | Pub/Sub | Service Bus | B11 | |
| Streaming event | Kafka | MSK / Kinesis | Pub/Sub / Managed Kafka | Event Hubs | I05, A07 | |
| Load balancer | Nginx / HAProxy | ELB (ALB/NLB) | Cloud Load Balancing | Azure Load Balancer / App Gateway | B08 | |
| CDN | Nginx cache | CloudFront | Cloud CDN | Azure CDN / Front Door | I10 | |
| Pencarian | Elasticsearch / OpenSearch | OpenSearch Service | (Elastic Cloud) | (Elastic Cloud / AI Search) | I11 | |
| Metrik & dashboard | Prometheus + Grafana | CloudWatch / Managed Prometheus | Cloud Monitoring | Azure Monitor | B12 | |
| Tracing | OpenTelemetry + Jaeger | X-Ray | Cloud Trace | Application Insights | I08, A10 | |
| Orkestrasi container | Kubernetes (kind/minikube) | EKS | GKE | AKS | I12 | |
| Penyimpanan rahasia | `.env` (lab saja) | Secrets Manager | Secret Manager | Key Vault | A11 | |
| DNS | (lokal) | Route 53 | Cloud DNS | Azure DNS | B02 | |
