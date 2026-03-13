# Automated Alert-to-Ticket System

A production-style incident management pipeline built on a 3-node KVM lab.

## Architecture
```
Grafana Alert fires
      ↓
HTTP POST → Python Flask (VM2:5001)
      ↓
GitHub Issues API → Auto-created ticket
```

## Stack
- Python Flask — webhook receiver
- Grafana — alert source and webhook trigger
- GitHub Issues API — ticketing backend
- systemd — service management on RHEL 9.7
- Prometheus + Node Exporter — metrics pipeline

## Alert Rules
- CPU > 80% → High CPU Alert
- RAM > 85% → High RAM Alert  
- Disk > 85% → Disk Almost Full Alert

## What Each File Does
- `app.py` — Flask webhook receiver and GitHub API client
- `config.py.example` — configuration template (copy to config.py)
- `alert-to-ticket.service` — systemd unit file

## How It Works
1. stress-ng simulates CPU spike on VM3
2. Prometheus detects threshold breach
3. Grafana alert fires and sends webhook to Flask
4. Flask parses payload — extracts alert name, instance, severity
5. GitHub Issues API creates structured ticket automatically
6. Ticket includes severity label, VM instance, timestamp, checklist

## Skills Demonstrated
Python · Flask · REST APIs · GitHub API · systemd · 
RHEL 9.7 · Grafana Webhooks · Linux Administration · 
Incident Management · Observability
