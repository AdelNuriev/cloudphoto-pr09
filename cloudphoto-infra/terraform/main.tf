terraform {
  required_providers {
    yandex = {
      source  = "yandex-cloud/yandex"
      version = "~> 0.260"
    }
  }
}

provider "yandex" {
  service_account_key_file = pathexpand("~/cl/keys/terraform.json")
  folder_id                = var.folder_id
}

variable "folder_id" {
  type = string
}

variable "dns_zone_id" {
  type = string
}

variable "certificate_id" {
  type = string
}

variable "photos_domain" {
  type    = string
  default = "photos.pr09.itiscl.ru"
}

data "yandex_dns_zone" "zone" {
  dns_zone_id = var.dns_zone_id
}

data "yandex_cm_certificate" "certificate" {
  certificate_id  = var.certificate_id
  wait_validation = true
}

resource "yandex_storage_bucket" "metadata" {
  bucket = "itiscl-pr09-photos"
}

resource "yandex_storage_bucket" "photos" {
  bucket = var.photos_domain

  website {
    index_document = "index.html"
  }

  https {
    certificate_id = data.yandex_cm_certificate.certificate.id
  }

  anonymous_access_flags {
    read        = true
    list        = true
    config_read = false
  }
}

resource "yandex_iam_service_account" "cloudphoto" {
  name        = "pr09-cloudphoto"
  description = "Сервисный аккаунт для утилиты cloudphoto"
}

resource "yandex_resourcemanager_folder_iam_member" "cloudphoto" {
  folder_id = var.folder_id
  role      = "storage.editor"
  member    = "serviceAccount:${yandex_iam_service_account.cloudphoto.id}"
}

resource "yandex_iam_service_account_static_access_key" "cloudphoto" {
  service_account_id = yandex_iam_service_account.cloudphoto.id
  description        = "Статический ключ для cloudphoto"
}

resource "yandex_dns_recordset" "photos" {
  zone_id = data.yandex_dns_zone.zone.id
  name    = "photos"
  type    = "ANAME"
  ttl     = 60
  data    = ["${var.photos_domain}.website.yandexcloud.net."]
}

output "metadata_bucket" { value = yandex_storage_bucket.metadata.bucket }
output "photos_bucket"   { value = yandex_storage_bucket.photos.bucket }
output "photos_domain"   { value = var.photos_domain }
output "access_key"      { value = yandex_iam_service_account_static_access_key.cloudphoto.access_key }
output "secret_key" {
  value     = yandex_iam_service_account_static_access_key.cloudphoto.secret_key
  sensitive = true
}
