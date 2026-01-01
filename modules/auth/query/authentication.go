package query

type authQuery struct{}

type IAuthQuery interface {
	Create(userID int64, password string) error
	UpdatePassword(userID int64, password string) error
	Login(userID int64, password string) error
	Logout(userID int64) error
}

func (authQuery authQuery) Create(userID int64, password string) error {
	return nil
}

func (authQuery authQuery) UpdatePassword(userID int64, password string) error {
	return nil
}

func (authQuery authQuery) Login(userID int64, password string) error {
	return nil
}

func (authQuery authQuery) Logout(userID int64) error {
	return nil
}
