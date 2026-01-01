package http_presenter

import (
	"github.com/system-architecture/m/modules/auth/application"
	"github.com/system-architecture/m/modules/auth/presenter"
	"github.com/system-architecture/m/modules/auth/query"
)

type AuthHandlers struct {
	authHandler presenter.IAuthPresentation
}

func NewHandler() *AuthHandlers {
	iauthq := query.NewAuthQuery()
	iauthapp := application.NewAuthApp(iauthq)
	authHnd := presenter.NewAuthPresentation(iauthapp)

	return &AuthHandlers{
		authHandler: authHnd,
	}
}
