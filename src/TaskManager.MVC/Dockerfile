FROM mcr.microsoft.com/dotnet/sdk:10.0.401 AS build
WORKDIR /source
COPY global.json ./
COPY deployment/RenderHosting.cs deployment/
COPY src/TaskManager.MVC/ src/TaskManager.MVC/
RUN dotnet publish src/TaskManager.MVC/TaskManager.MVC.API/TaskManager.MVC.API.csproj -c Release -o /out /p:UseAppHost=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /out/ ./
ENV ASPNETCORE_ENVIRONMENT=Production \
    DOTNET_gcServer=0 \
    PORT=10000
EXPOSE 10000
USER $APP_UID
ENTRYPOINT ["dotnet", "TaskManager.MVC.API.dll"]
