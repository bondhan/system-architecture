package model

type UserAuth struct {
	ID          int64   `json:"id"`
	UserID      int64   `json:"user_id"`
	Password    string  `json:"password"`
	LoginStatus string  `json:"login_status"`
	CreatedAt   string  `json:"created_at"`
	UpdatedAt   string  `json:"updated_at"`
	DeletedAt   *string `json:"deleted_at"`
}

var AuthData []UserAuth
