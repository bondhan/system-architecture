package domain

type User struct {
	FirstName string  `json:"firstName"`
	LastName  *string `json:"lastName,omitempty"`
	Email     string  `json:"email"`
	Mobile    string  `json:"mobile"`
}

type IUser interface {
}
