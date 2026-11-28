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
| Fault injection / chaos | Toxiproxy, endpoint `/chaos` | Fault Injection Service | (Chaos Mesh di GKE) | Chaos Studio | A01, A10 | |
| Koordinasi & konsensus | etcd | (etcd di balik EKS) | (etcd di balik GKE) | (etcd di balik AKS) | A03 | |
| Workflow / saga | Orkestrator Go | Step Functions | Workflows | Durable Functions / Logic Apps | A04 | |
| CDC | Relay outbox (polling) | DMS | Datastream | (Debezium di Event Hubs) | A04 | |
| KV terdistribusi (gaya Dynamo/Cassandra) | KV store Go | Keyspaces / DynamoDB | Bigtable | Cosmos DB | A05, A06 | |
| Stream processing | Agregator Go di atas Kafka | Managed Service for Apache Flink | Dataflow | Stream Analytics | A07 | |
| Replika & DR lintas region | Streaming replication PostgreSQL | Aurora Global Database / RDS cross-region replica | Cloud SQL cross-region replica | Azure SQL geo-replication | A08 | |
| Routing global & failover | (simulasi) | Route 53 | Cloud DNS + global LB | Front Door / Traffic Manager | A08 | |
| Database dengan konsistensi global | (tidak di lab) | Aurora DSQL | Spanner | Cosmos DB (strong) | A03, A08 | |
| Identitas workload & mTLS | CA Go + mTLS | IAM roles for service accounts, App Mesh | Workload Identity, Cloud Service Mesh | Managed Identity, Istio add-on | A11 | |
| Manajemen kunci | (tidak di lab) | KMS | Cloud KMS | Key Vault | A08, A11 | |
| Perkiraan biaya | `alat biaya` + harga contoh | Pricing Calculator / Cost Explorer | Pricing Calculator | Pricing Calculator / Cost Management | A11 | |
