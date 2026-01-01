package http

import (
	"github.com/go-chi/chi/v5"
)

func NewRouter(r *chi.Mux) {
	chi.NewRouter()
	r.Route("/auth", func(rc chi.Router) {
		rc.Post("/{id}", nil)
		rc.Patch("/{id}", nil)
		rc.Get("/{id}", nil)
		rc.Post("/{id}/login", nil)
		rc.Post("/{id}/logout", nil)
	})
}
