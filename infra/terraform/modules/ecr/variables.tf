variable "name_prefix" {
  type = string
}

variable "force_delete" {
  type    = bool
  default = false
}

variable "max_image_count" {
  type    = number
  default = 10
}

variable "tags" {
  type    = map(string)
  default = {}
}
