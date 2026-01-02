package database

type User struct {
	ID        int64   `json:"id"`
	Firstname string  `json:"firstname"`
	Lastname  *string `json:"lastname"`
	Email     string  `json:"email"`
	Mobile    string  `json:"mobile"`
	CreatedAt string  `json:"created_at"`
	UpdatedAt string  `json:"updated_at"`
	DeletedAt *string `json:"deleted_at"`
}

var UserData []User
