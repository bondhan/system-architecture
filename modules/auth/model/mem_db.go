package model

type authentication struct {
	id           int64   `json:"id"`
	user_id      int64   `json:"user_id"`
	password     string  `json:"password"`
	login_status string  `json:"login_status"`
	created_at   string  `json:"created_at"`
	updated_at   string  `json:"updated_at"`
	deleted_at   *string `json:"deleted_at"`
}

var Authentication []authentication
