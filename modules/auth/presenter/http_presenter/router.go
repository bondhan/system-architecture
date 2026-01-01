package http_presenter

import (
	"github.com/go-chi/chi/v5"
)

func NewRouter(r *chi.Mux, authHnd *AuthHandlers) {

	r.Route("/auth", func(rc chi.Router) {
		rc.Post("/", authHnd.authHandler.CreateAuthentication)
		rc.Get("/{user_id}", authHnd.authHandler.GetSessionDetail)
		rc.Patch("/{user_id}", authHnd.authHandler.UpdatePassword)
		rc.Post("/{user_id}/login", authHnd.authHandler.Login)
		rc.Post("/{user_id}/logout", authHnd.authHandler.Logout)
	})
}
