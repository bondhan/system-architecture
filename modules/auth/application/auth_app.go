package application

import (
	"fmt"
	"time"

	"github.com/system-architecture/m/modules/auth/model"
	"github.com/system-architecture/m/modules/auth/query"
)

type authApp struct {
	iAuthQ query.IAuthQuery
}

func NewAuthApp(iauthq query.IAuthQuery) *authApp {
	return &authApp{
		iAuthQ: iauthq,
	}
}

type IAuthApp interface {
	Create(userID int64, password string) error
	Get(ID int64) *model.UserAuth
	Login() error
	Logout() error
}

func (a *authApp) Create(userID int64, password string) error {
	auth := model.UserAuth{
		UserID:    userID,
		Password:  password,
		CreatedAt: time.Now().String(),
		UpdatedAt: time.Now().String(),
		DeletedAt: nil,
	}

	err := a.iAuthQ.Save(auth)
	if err != nil {
		return fmt.Errorf("error saving to DB, err: %v", err)
	}

	return nil
}

func (a *authApp) Get(userID int64) *model.UserAuth {
	authData := a.iAuthQ.Get(userID)

	return authData
}

func (a *authApp) Login() error {
	return nil
}

func (a *authApp) Logout() error {
	return nil
}
