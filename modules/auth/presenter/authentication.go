package presenter

import (
	"net/http"

	. "github.com/bondhan/golib/respond"
	"github.com/go-chi/chi/v5"
	"github.com/spf13/cast"
	"github.com/system-architecture/m/modules/auth/application"
)

type authPresentation struct {
	IAuthApp application.IAuthApp
}

type IAuthPresentation interface {
	CreateAuthentication(w http.ResponseWriter, r *http.Request)
	UpdatePassword(w http.ResponseWriter, r *http.Request)
	GetSessionDetail(w http.ResponseWriter, r *http.Request)
	Login(w http.ResponseWriter, r *http.Request)
	Logout(w http.ResponseWriter, r *http.Request)
}

func NewAuthPresentation(IAuthApp application.IAuthApp) IAuthPresentation {
	return &authPresentation{IAuthApp: IAuthApp}
}

func (a *authPresentation) CreateAuthentication(w http.ResponseWriter, r *http.Request) {
	authReq, err := NewAuthReq(r)
	if err != nil {
		Error(w, http.StatusInternalServerError, err)
		return
	}

	err = a.IAuthApp.Create(authReq.UserID, authReq.Password)
	if err != nil {
		Error(w, http.StatusInternalServerError, err)
		return
	}

	Success(w, http.StatusCreated)
}

func (a *authPresentation) GetSessionDetail(w http.ResponseWriter, r *http.Request) {
	userId := cast.ToInt64(chi.URLParam(r, "user_id"))
	detail := a.IAuthApp.Get(userId)

	JSON(w, http.StatusOK, detail)
	return
}

func (a *authPresentation) UpdatePassword(w http.ResponseWriter, r *http.Request) {

	Success(w, http.StatusOK)
}

func (a *authPresentation) Login(w http.ResponseWriter, r *http.Request) {

	Success(w, http.StatusOK)
}

func (a *authPresentation) Logout(w http.ResponseWriter, r *http.Request) {

	Success(w, http.StatusOK)
}
