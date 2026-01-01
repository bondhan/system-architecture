package query

import (
	"fmt"

	"github.com/system-architecture/m/modules/auth/model"
)

type authQuery struct{}

type IAuthQuery interface {
	Save(authentication model.UserAuth) error
	Get(userID int64) *model.UserAuth
	UpdatePassword(userID int64, password string) error
	Login(userID int64, password string) error
	Logout(userID int64) error
}

func NewAuthQuery() IAuthQuery {
	return &authQuery{}
}

func (authQuery authQuery) Save(authentication model.UserAuth) error {

	if authQuery.Get(authentication.UserID) != nil {
		return fmt.Errorf("data already exists")
	}

	authentication.ID = int64(len(model.AuthData) + 1)
	model.AuthData = append(model.AuthData, authentication)

	return nil
}

func (authQuery authQuery) Get(userID int64) *model.UserAuth {
	for _, v := range model.AuthData {
		if v.UserID == userID {
			return &v
		}
	}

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
