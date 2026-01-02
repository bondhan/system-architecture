package main

import (
	"context"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/go-chi/chi/v5"
	"github.com/go-chi/chi/v5/middleware"
	"github.com/sirupsen/logrus"

	"github.com/system-architecture/m/modules/auth/presenter/http_presenter"
)

func main() {

	r := chi.NewRouter()
	r.Use(middleware.Logger)

	r.Get("/", func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte("I am alive"))
	})

	//Auth
	authHandlers := http_presenter.NewHandler()
	http_presenter.NewRouter(r, authHandlers)

	RunHttpServer(logrus.New(), "30000", r)
}

func RunHttpServer(logger *logrus.Logger, port string, r *chi.Mux) {
	server := &http.Server{Addr: ":" + port, Handler: r}
	go func() {
		logger.Info("application started at port:", port)
		if err := server.ListenAndServe(); err != http.ErrServerClosed {
			logger.Error(err)
			return
		}
	}()

	// Setting up a channel to capture system signals
	stop := make(chan os.Signal, 1)
	signal.Notify(stop, os.Interrupt, syscall.SIGHUP, syscall.SIGINT, syscall.SIGTERM, syscall.SIGQUIT, syscall.SIGKILL)

	//wait forever until 1 of signals above are received
	<-stop

	// send warning that we are closing
	logger.Warnf("got signal: %v, closing gracefully", stop)

	// wait 5 second in background while server is trying to shut down
	ctxKafka, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()

	//try to shut down the server
	logger.Warn("shutting down http server")
	if err := server.Shutdown(ctxKafka); err != nil {
		logger.Error(err)
	}
}
