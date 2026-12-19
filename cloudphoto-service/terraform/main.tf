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

variable "folder_id"       { type = string }
variable "registry_id"     { type = string }
variable "metadata_bucket" { type = string }
variable "photos_bucket"   { type = string }
variable "photos_domain"   { type = string }
variable "access_key"      { type = string }
variable "secret_key" { 
    type = string
    sensitive = true
}

resource "yandex_iam_service_account" "cloudphoto_runner" {
  name        = "pr09-cloudphoto-runner"
  description = "Сервисный аккаунт для контейнера cloudphoto"
}

resource "yandex_resourcemanager_folder_iam_member" "cloudphoto_registry" {
  folder_id = var.folder_id
  role      = "container-registry.images.puller"
  member    = "serviceAccount:${yandex_iam_service_account.cloudphoto_runner.id}"
}

resource "yandex_serverless_container" "cloudphoto" {
  name               = "pr09-cloudphoto"
  memory             = 256
  execution_timeout  = "60s"
  service_account_id = yandex_iam_service_account.cloudphoto_runner.id

  image {
    url = "cr.yandex/${var.registry_id}/pr09-cloudphoto:latest"

    environment = {
      META_BUCKET           = var.metadata_bucket
      PHOTOS_BUCKET         = var.photos_bucket
      PUBLIC_BASE           = "https://${var.photos_domain}"
      AWS_ACCESS_KEY_ID     = var.access_key
      AWS_SECRET_ACCESS_KEY = var.secret_key
    }
  }
}

output "container_id" {
  value = yandex_serverless_container.cloudphoto.id
}
