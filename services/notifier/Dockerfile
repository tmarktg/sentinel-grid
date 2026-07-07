FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src

COPY Notifier/Notifier.csproj Notifier/
RUN dotnet restore Notifier/Notifier.csproj

COPY Notifier/ Notifier/
RUN dotnet publish Notifier/Notifier.csproj -c Release -o /app --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:8.0
WORKDIR /app
COPY --from=build /app .

ENV ASPNETCORE_HTTP_PORTS=8080
EXPOSE 8080

ENTRYPOINT ["dotnet", "Notifier.dll"]
