variable "name_prefix" {
  type = string
}

variable "recovery_window_in_days" {
  type    = number
  default = 7
}

variable "twilio_account_sid" {
  type      = string
  default   = ""
  sensitive = true
}

variable "twilio_auth_token" {
  type      = string
  default   = ""
  sensitive = true
}

variable "twilio_from_number" {
  type    = string
  default = ""
}

variable "tags" {
  type    = map(string)
  default = {}
}
