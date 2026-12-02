p <- 'extension_v6'
sites <- read.csv(file.path(p,'data/candidate_sites.csv'))
for (s in sites$site_id) {
 pieces <- lapply(2021:2025,function(y) {
  e<-new.env(); load(file.path(p,sprintf('data/raw/%s_%s.RData',s,y)),e)
  x<-e[[paste0(s,'_',y)]]; names(x)<-tolower(names(x))
  stopifnot(all(x$code==s), 'o3' %in% names(x))
  class(x$date)<-c('POSIXct','POSIXt')
  data.frame(time=format(x$date,'%Y-%m-%dT%H:%M:%SZ',tz='GMT'),o3=x$o3)
 })
 write.csv(do.call(rbind,pieces),file.path(p,paste0('data/',s,'_air.csv')),row.names=FALSE,na='')
}
